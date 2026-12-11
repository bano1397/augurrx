"""FAERS evidence tools. Each returns structured values and records an Evidence item."""
from __future__ import annotations

from datetime import date, timedelta

from . import stats
from .ledger import Evidence, Ledger
from .openfda import OpenFDA, date_clause, drug_clause, event_clause

PT_FIELD = "patient.reaction.reactionmeddrapt.exact"


def _iso(d: date) -> str:
    return d.isoformat()


def drug_field(fda: OpenFDA, drugs: list[str], as_of: date) -> str:
    """Use the FDA-harmonised generic name; fall back to the reported active substance when the harmonised
    field has no reports at all (it is missing for some products, e.g. dulaglutide, tirzepatide)."""
    n, _ = fda.event_total(f"{drug_clause(drugs, 'generic')} AND {date_clause(as_of)}")
    return "generic" if n > 0 else "substance"


def disproportionality(
    fda: OpenFDA,
    ledger: Ledger,
    drugs: list[str],
    pts: list[str],
    as_of: date,
    min_cases: int = stats.DEFAULT_MIN_CASES,
) -> Evidence:
    field = drug_field(fda, drugs, as_of)
    dc, ec, tc = drug_clause(drugs, field), event_clause(pts), date_clause(as_of)
    a, r1 = fda.event_total(f"{dc} AND {ec} AND {tc}")
    n_drug, r2 = fda.event_total(f"{dc} AND {tc}")
    n_event, r3 = fda.event_total(f"{ec} AND {tc}")
    n_total, r4 = fda.event_total(tc)
    s = stats.compute(a, n_drug, n_event, n_total)
    summary = {
        "drugs": drugs,
        "pts": pts,
        "as_of": _iso(as_of),
        **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.to_dict().items()},
        "n_drug": n_drug,
        "n_event": n_event,
        "n_total": n_total,
        "sdr": stats.is_sdr(s, min_cases),
        "sdr_rule": f"ROR lower 95% CI > 1 and n >= {min_cases}",
        "sdr_mhra": stats.is_sdr_mhra(s),
        "drug_field": field,
    }
    raw = "\n".join(r.raw for r in (r1, r2, r3, r4))
    return ledger.add(
        tool="faers_disproportionality",
        request={"drugs": drugs, "pts": pts, "as_of": _iso(as_of)},
        summary=summary,
        source_url=r1.url,
        raw_response=raw,
        as_of=_iso(as_of),
        cached=all(r.cached for r in (r1, r2, r3, r4)),
    )


def screen(fda: OpenFDA, ledger: Ledger, drugs: list[str], as_of: date, top_n: int = 50) -> Evidence:
    """Most-reported event terms for the drug, as of the date."""
    terms, r = fda.event_count(f"{drug_clause(drugs, drug_field(fda, drugs, as_of))} AND {date_clause(as_of)}", PT_FIELD,
                               limit=top_n)
    return ledger.add(
        tool="faers_screen",
        request={"drugs": drugs, "as_of": _iso(as_of), "top_n": top_n},
        summary={"drugs": drugs, "as_of": _iso(as_of), "terms": [{"pt": t, "n": n} for t, n in terms]},
        source_url=r.url,
        raw_response=r.raw,
        as_of=_iso(as_of),
        cached=r.cached,
    )


def quarter_ends(as_of: date, quarters: int) -> list[date]:
    """The last `quarters` quarter-end dates up to and including the quarter containing as_of,
    capped at as_of itself (never a date after as_of)."""
    out: list[date] = []
    y, q = as_of.year, (as_of.month - 1) // 3
    for k in range(quarters - 1, -1, -1):
        qq = q - k
        yy = y + qq // 4
        qq %= 4
        m = 3 * qq + 3
        nxt = date(yy + (m // 12), (m % 12) + 1, 1)
        out.append(min(nxt - timedelta(days=1), as_of))
    return out


def trend(fda: OpenFDA, ledger: Ledger, drugs: list[str], pts: list[str], as_of: date, quarters: int = 8) -> Evidence:
    """Cumulative n and ROR at each quarter end up to as_of (point-in-time at every step)."""
    dc, ec = drug_clause(drugs, drug_field(fda, drugs, as_of)), event_clause(pts)
    rows, raws, first_url, all_cached = [], [], None, True
    for qd in quarter_ends(as_of, quarters):
        tc = date_clause(qd)
        a, r1 = fda.event_total(f"{dc} AND {ec} AND {tc}")
        nd, r2 = fda.event_total(f"{dc} AND {tc}")
        ne, r3 = fda.event_total(f"{ec} AND {tc}")
        nt, r4 = fda.event_total(tc)
        s = stats.compute(a, nd, ne, nt)
        rows.append({
            "date": _iso(qd), "n": a, "n_drug": nd,
            "ror": round(s.ror, 3) if s.ror else None,
            "ror_lo": round(s.ror_lo, 3) if s.ror_lo else None,
            "sdr": stats.is_sdr(s),
        })
        raws += [r1.raw, r2.raw, r3.raw, r4.raw]
        first_url = first_url or r1.url
        all_cached = all_cached and all(r.cached for r in (r1, r2, r3, r4))
    # new reports per quarter, used by the notoriety / stimulated-reporting check
    for i, row in enumerate(rows):
        row["new_n"] = row["n"] - (rows[i - 1]["n"] if i else 0)
    first_sdr = next((r["date"] for r in rows if r["sdr"]), None)
    return ledger.add(
        tool="faers_trend",
        request={"drugs": drugs, "pts": pts, "as_of": _iso(as_of), "quarters": quarters},
        summary={"drugs": drugs, "pts": pts, "as_of": _iso(as_of), "quarters": rows, "first_sdr_quarter": first_sdr},
        source_url=first_url or "",
        raw_response="\n".join(raws),
        as_of=_iso(as_of),
        cached=all_cached,
    )


def _case_summary(rec: dict, drugs: list[str]) -> dict:
    pat = rec.get("patient", {}) or {}
    drugs_l = [normal.lower() for normal in drugs]
    suspect, concomitant, dechallenge, rechallenge, start = [], [], [], [], []
    target_is_suspect = False
    for d in pat.get("drug", []) or []:
        names = [n.lower() for n in (d.get("openfda", {}) or {}).get("generic_name", [])] or [
            (d.get("medicinalproduct") or "").lower()
        ]
        is_target = any(any(t in n for t in drugs_l) for n in names)
        label = names[0] if names else "?"
        if d.get("drugcharacterization") == "1":
            suspect.append(label)
            if is_target:
                target_is_suspect = True
        else:
            concomitant.append(label)
        if is_target:
            dechallenge.append(d.get("actiondrug"))
            rechallenge.append(d.get("drugrecurreadministration"))
            if d.get("drugstartdate"):
                start.append(d["drugstartdate"])
    primary = rec.get("primarysource", {}) or {}
    return {
        "report_id": rec.get("safetyreportid"),
        "received": rec.get("receivedate"),
        "country": rec.get("occurcountry") or primary.get("reportercountry"),
        "reporter_qualification": primary.get("qualification"),  # 1 physician, 2 pharmacist, 3 other HCP, 5 consumer
        "serious": rec.get("serious"),
        "death": rec.get("seriousnessdeath"),
        "hospitalisation": rec.get("seriousnesshospitalization"),
        "age": pat.get("patientonsetage"),
        "sex": pat.get("patientsex"),
        "suspect_drugs": sorted(set(suspect))[:8],
        "concomitant_count": len(concomitant),
        "target_is_suspect": target_is_suspect,  # FAERS drugcharacterization 1 = primary suspect
        "target_actiondrug": dechallenge[:1],  # 1 withdrawn,2 reduced,3 increased,4 unchanged
        "target_rechallenge": rechallenge[:1],
        "target_start": start[:1],
        "reactions": [r.get("reactionmeddrapt") for r in pat.get("reaction", []) or []][:10],
        "companynumb": rec.get("companynumb"),
    }


def case_series(fda: OpenFDA, ledger: Ledger, drugs: list[str], pts: list[str], as_of: date, sample: int = 20) -> Evidence:
    recs, r = fda.event_records(
        f"{drug_clause(drugs, drug_field(fda, drugs, as_of))} AND {event_clause(pts)} AND {date_clause(as_of)}",
        limit=sample)
    cases = [_case_summary(x, drugs) for x in recs]
    n = len(cases) or 1
    agg = {
        "sampled": len(cases),
        "physician_or_hcp_reported": sum(1 for c in cases if c["reporter_qualification"] in ("1", "2", "3")),
        "consumer_reported": sum(1 for c in cases if c["reporter_qualification"] == "5"),
        "serious": sum(1 for c in cases if c["serious"] == "1"),
        "deaths": sum(1 for c in cases if c["death"] == "1"),
        # actiondrug 1 = "drug withdrawn". It says nothing about whether the reaction then resolved,
        # so it is NOT positive dechallenge (FAERS does not code the outcome after withdrawal).
        "drug_withdrawn": sum(1 for c in cases if c["target_actiondrug"] and c["target_actiondrug"][0] == "1"),
        "target_not_primary_suspect": sum(1 for c in cases if not c["target_is_suspect"]),
        "multiple_suspects": sum(1 for c in cases if len(c["suspect_drugs"]) > 1),
        "possible_duplicates": n - len({(c["age"], c["sex"], c["received"], tuple(c["reactions"][:3])) for c in cases}) if cases else 0,
    }
    return ledger.add(
        tool="faers_case_series",
        request={"drugs": drugs, "pts": pts, "as_of": _iso(as_of), "sample": sample},
        summary={"drugs": drugs, "pts": pts, "as_of": _iso(as_of), "aggregate": agg, "cases": cases},
        source_url=r.url,
        raw_response=r.raw,
        as_of=_iso(as_of),
        cached=r.cached,
    )
