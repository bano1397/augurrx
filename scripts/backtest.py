"""Backtest harness: replay cases with data frozen at past dates and score against regulator outcomes.

  uv run python scripts/backtest.py --baseline          # statistics only, all 137 Harpaz pairs (no AI, free)
  uv run python scripts/backtest.py --curated           # quarterly point-in-time trends for recent regulator decisions
  uv run python scripts/backtest.py --agent 30          # AugurRx agent on a stratified subset (calls Claude, costs money)

Writes data/backtest/results.json (read by the /backtest page). Every number is computed here; nothing is hand-entered.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

env = ROOT / ".env"
if env.exists():
    for line in env.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip())

from augurrx import faers, pipeline, stats  # noqa: E402
from augurrx.cache import FileCache  # noqa: E402
from augurrx.ledger import Ledger  # noqa: E402
from augurrx.openfda import OpenFDA  # noqa: E402

OUT = ROOT / "data/backtest/results.json"
RUNS_DIR = ROOT / "data/backtest/runs"
CACHE = FileCache(ROOT / "data/cache")
HARPAZ_ASOF = date(2012, 12, 31)
SUI = ["SUICIDAL IDEATION", "SUICIDE ATTEMPT", "COMPLETED SUICIDE", "SUICIDAL BEHAVIOUR", "DEPRESSION SUICIDAL"]

# Recent regulator decisions (verified 18-20 Nov 2026; sources in README / docs)
CURATED = [
    ("naion", ["semaglutide"], ["OPTIC ISCHAEMIC NEUROPATHY"], "positive", "EMA PRAC: very rare side effect", "2025-06-06", ""),
    ("ileus", ["semaglutide"], ["ILEUS", "ILEUS PARALYTIC"], "positive", "FDA Ozempic label adds ileus", "2023-09-25",
     "AugurRx found ileus already in the oral semaglutide (Rybelsus) label of Jan 2023."),
    ("fournier", ["canagliflozin", "dapagliflozin", "empagliflozin"], ["FOURNIER^S GANGRENE"], "positive",
     "FDA safety communication", "2018-08-29", "Rare event: too few reports for statistics before the warning."),
    ("fq-aorta", ["levofloxacin", "ciprofloxacin", "moxifloxacin"], ["AORTIC ANEURYSM", "AORTIC DISSECTION", "AORTIC RUPTURE"],
     "positive", "FDA safety communication", "2018-12-20", "FDA had said 'no association' in May 2017."),
    ("finasteride", ["finasteride"], SUI, "positive", "EMA PRAC: suicidal ideation confirmed", "2025-05-08",
     "Mood changes were already labelled."),
    ("pse-pres", ["pseudoephedrine"], ["POSTERIOR REVERSIBLE ENCEPHALOPATHY SYNDROME", "REVERSIBLE CEREBRAL VASOCONSTRICTION SYNDROME"],
     "positive", "EMA CHMP: PRES/RCVS restrictions", "2024-01-25", "Signal came from EU data; not visible in FAERS."),
    ("glp1-suicide", ["semaglutide"], SUI, "negative", "EMA PRAC: no causal link", "2024-04-12", ""),
    ("glp1-thyroid", ["semaglutide", "liraglutide"], ["THYROID CANCER", "MEDULLARY THYROID CANCER", "PAPILLARY THYROID CANCER"],
     "negative", "EMA PRAC: no causal link", "2023-10-26", "Statistical signal driven by an existing boxed warning."),
    ("lira-suicide", ["liraglutide"], SUI, "negative", "EMA PRAC: no causal link", "2024-04-12", ""),
]


def load() -> dict:
    return json.loads(OUT.read_text()) if OUT.exists() else {}


def save(d: dict) -> None:
    d["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, indent=1, default=str))


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """95% Wilson score interval for a proportion (small samples)."""
    if n == 0:
        return None
    import math

    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def metrics(rows: list[tuple[int, bool | None]]) -> dict:
    tp = sum(1 for t, p in rows if t == 1 and p)
    fn = sum(1 for t, p in rows if t == 1 and not p)
    fp = sum(1 for t, p in rows if t == 0 and p)
    tn = sum(1 for t, p in rows if t == 0 and not p)
    und = sum(1 for _, p in rows if p is None)
    div = lambda a, b: round(a / b, 3) if b else None  # noqa: E731
    return {"sensitivity": div(tp, tp + fn), "specificity": div(tn, tn + fp), "ppv": div(tp, tp + fp),
            "tp": tp, "fn": fn, "fp": fp, "tn": tn, "undecided": und,
            "ci": {"sensitivity": wilson(tp, tp + fn), "specificity": wilson(tn, tn + fp), "ppv": wilson(tp, tp + fp)}}


def harpaz() -> list[dict]:
    return json.loads((ROOT / "data/reference/harpaz2014.json").read_text())["pairs"]


def run_baseline() -> None:
    fda = OpenFDA(cache=CACHE)
    led = Ledger("baseline")
    rows = []
    for p in harpaz():
        ev = faers.disproportionality(fda, led, [p["drug"]], p["pts_narrow"], HARPAZ_ASOF)
        s = ev.summary
        rows.append({"drug": p["drug"], "event": p["event"], "truth": p["truth"], "n": s["a"], "ror": s["ror"],
                     "ror_lo": s["ror_lo"], "prr": s["prr"], "chi2": s["chi2"],
                     "sdr5": bool(s["ror_lo"] and s["ror_lo"] > 1 and s["a"] >= 5),
                     "sdr3": bool(s["ror_lo"] and s["ror_lo"] > 1 and s["a"] >= 3),
                     "mhra": bool(s["sdr_mhra"])})
        print(f'{p["truth"]} {p["drug"]:18} {p["event"][:38]:38} n={s["a"]:5} lo={s["ror_lo"]}', flush=True)
    d = load()
    d["reference"] = ("Harpaz et al. 2014 time-indexed reference standard (62 FDA label changes in 2013 + 75 negative "
                      "controls), statistics as of 2012-12-31")
    d["baseline"] = {
        "rule": "ROR lower 95% CI > 1 and n >= 5", "n_pairs": len(rows), "as_of": HARPAZ_ASOF.isoformat(),
        "metrics": metrics([(r["truth"], r["sdr5"]) for r in rows]),
        "by_rule": {"ROR lo > 1, n >= 5": metrics([(r["truth"], r["sdr5"]) for r in rows]),
                    "ROR lo > 1, n >= 3": metrics([(r["truth"], r["sdr3"]) for r in rows]),
                    "PRR >= 2, chi2 >= 4, n >= 3": metrics([(r["truth"], r["mhra"]) for r in rows])},
        "pairs": rows,
    }
    save(d)
    print(json.dumps(d["baseline"]["by_rule"], indent=1))


def _months(a: date, b: date) -> int:
    return round((b - a).days / 30.44)


def run_curated() -> None:
    fda = OpenFDA(cache=CACHE)
    led = Ledger("curated")
    out = []
    for cid, drugs, pts, truth, action, action_date, note in CURATED:
        ad = date.fromisoformat(action_date)
        tr = faers.trend(fda, led, drugs, pts, ad, quarters=24)
        q = tr.summary["quarters"]
        first = tr.summary["first_sdr_quarter"]
        lower_bound = bool(first and q and first == q[0]["date"])  # signal already present at window start
        lead = _months(date.fromisoformat(first), ad) if first and truth == "positive" else None
        out.append({"id": cid, "drug": ", ".join(drugs),
                    "event": ", ".join(p.replace("^", "'").capitalize() for p in pts),
                    "truth": truth, "action": action, "action_date": action_date, "first_sdr": first,
                    "lead_months": lead, "lead_is_lower_bound": lower_bound, "quarters": q,
                    "note": note or ("Statistics flag it; validation decides." if first else "No statistical signal.")})
        print(cid, first, lead, flush=True)
    d = load()
    d["curated"] = out
    save(d)


def _select_agent_pairs(n: int, exclude: set | None = None) -> list[dict]:
    base = load().get("baseline", {}).get("pairs")
    if not base:
        raise SystemExit("run --baseline first")
    meta = {(p["drug"], p["event"]): p for p in harpaz()}
    exclude = exclude or set()
    base = [r for r in base if (r["drug"], r["event"]) not in exclude]
    fps = [r for r in base if r["truth"] == 0 and r["sdr5"]]
    tps = [r for r in base if r["truth"] == 1 and r["sdr5"]]
    low_pos = [r for r in base if r["truth"] == 1 and not r["sdr5"] and r["n"] >= 1]
    tns = [r for r in base if r["truth"] == 0 and not r["sdr5"] and r["n"] >= 3]
    k = max(n // 4, 1)
    chosen = fps[: n - 3 * k] + tps[:k] + low_pos[:k] + tns[:k]
    return [{**r, "pts": meta[(r["drug"], r["event"])]["pts_narrow"]} for r in chosen][:n]


def run_agent(n: int, tag: str = "v1-dev", exclude_tag: str | None = None) -> None:
    """tag: name of this evaluation (prompt version + split). exclude_tag: pairs used by that evaluation are excluded,
    so a held-out test set never overlaps the development set."""
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    runs_dir = RUNS_DIR / tag
    runs_dir.mkdir(parents=True, exist_ok=True)
    same_as = {"v2-dev": "v1-dev", "v2.1-test": "v2-test"}.get(tag)
    if same_as:  # re-evaluate the exact same pairs as an earlier evaluation
        prev = load()["evaluations"][same_as]["cases"]
        keys = {(c["drug"], c["event"]) for c in prev}
        meta = {(p["drug"], p["event"]): p for p in harpaz()}
        base = {(r["drug"], r["event"]): r for r in load()["baseline"]["pairs"]}
        pairs = [{**base[k], "pts": meta[k]["pts_narrow"]} for k in keys]
    else:
        evs = load().get("evaluations", {})
        excl = {(c["drug"], c["event"]) for t in (exclude_tag or "").split(",") if t
                for c in evs.get(t, {}).get("cases", [])}
        pairs = _select_agent_pairs(n, excl)
    from concurrent.futures import ThreadPoolExecutor

    def one(p: dict) -> dict:
        slug = f'{p["drug"]}-{p["event"]}'.lower().replace(" ", "-").replace("/", "-")[:60]
        path = runs_dir / f"{slug}.json"
        if path.exists():
            run = json.loads(path.read_text())
        else:
            run = pipeline.new_run([p["drug"]], HARPAZ_ASOF, [p["pts"]], screen=False, label=f"backtest:{slug}")
            while run["status"] in ("SCREEN", "INVESTIGATE"):
                if run["status"] == "INVESTIGATE" and run["cursor"]["phase"] == "WRITE":
                    run["status"] = "AWAIT_HUMAN"  # backtest scores the verdict; the written report is not needed
                    break
                run = pipeline.advance(run, cache=CACHE)
            path.write_text(json.dumps(run, default=str))
        c = run["candidates"][0] if run["candidates"] else {}
        verdict = c.get("verdict", {}).get("final_verdict", "FAILED")
        print(f'{p["truth"]} {p["drug"]:15} {p["event"][:30]:30} sdr={p["sdr5"]} -> {verdict}  ${run["usage"]["cost_usd"]:.2f}', flush=True)
        return {"drug": p["drug"], "event": p["event"], "truth": p["truth"], "sdr": p["sdr5"], "n": p["n"],
                "verdict": verdict, "reason": c.get("verdict", {}).get("reason_code", run.get("error") or ""),
                "cost_usd": run["usage"]["cost_usd"], "run_file": f"data/backtest/runs/{tag}/{slug}.json"}

    with ThreadPoolExecutor(max_workers=4) as pool:
        cases = list(pool.map(one, pairs))
    cost = sum(c["cost_usd"] for c in cases)
    pred = lambda v: True if v == "VALIDATED_SIGNAL" else (None if v in ("NEEDS_MORE_DATA", "FAILED") else False)  # noqa: E731
    agent_rows = [(c["truth"], pred(c["verdict"])) for c in cases]
    d = load()
    d.setdefault("evaluations", {})[tag] = {
        "tag": tag, "n_pairs": len(cases), "model": "Claude Opus 5.5", "cost_usd": round(cost, 2), "as_of": HARPAZ_ASOF.isoformat(),
        "scoring": "VALIDATED_SIGNAL = positive; NOT_A_NEW_SIGNAL = negative; NEEDS_MORE_DATA counted as not flagged",
        "metrics": metrics([(t, bool(p)) for t, p in agent_rows]) | {"undecided": sum(1 for _, p in agent_rows if p is None)},
        "baseline_on_same_pairs": metrics([(c["truth"], c["sdr"]) for c in cases]),
        "metrics_follow_up": metrics([(c["truth"], c["verdict"] in ("VALIDATED_SIGNAL", "NEEDS_MORE_DATA")) for c in cases]),
        "cases": cases,
    }
    if tag.endswith("-test"):
        d["agent"] = d["evaluations"][tag]  # headline = held-out test set
    save(d)
    e = d["evaluations"][tag]
    print(tag, json.dumps(e["metrics"]), "stats:", json.dumps(e["baseline_on_same_pairs"]))


def run_blinded(n: int, source_tag: str = "v2-test") -> None:
    """Re-run held-out cases with drug/brand/event names hidden from the AI, and ask a no-data knowledge probe.
    Measures how much verdicts depend on what the model already 'knows'."""
    from concurrent.futures import ThreadPoolExecutor

    from augurrx.agents import knowledge_probe

    src = load()["evaluations"][source_tag]["cases"]
    pos = [c for c in src if c["truth"] == 1][: n // 2]
    neg = [c for c in src if c["truth"] == 0][: n - len(pos)]
    meta = {(p["drug"], p["event"]): p for p in harpaz()}
    runs_dir = RUNS_DIR / "v2-blind"
    runs_dir.mkdir(parents=True, exist_ok=True)

    def one(c: dict) -> dict:
        pts = meta[(c["drug"], c["event"])]["pts_narrow"]
        slug = f'{c["drug"]}-{c["event"]}'.lower().replace(" ", "-").replace("/", "-")[:60]
        path = runs_dir / f"{slug}.json"
        if path.exists():
            run = json.loads(path.read_text())
        else:
            run = pipeline.new_run([c["drug"]], HARPAZ_ASOF, [pts], blinded=True, screen=False, label=f"blind:{slug}")
            while run["status"] in ("SCREEN", "INVESTIGATE"):
                if run["status"] == "INVESTIGATE" and run["cursor"]["phase"] == "WRITE":
                    run["status"] = "AWAIT_HUMAN"
                    break
                run = pipeline.advance(run, cache=CACHE)
            pr = knowledge_probe(c["drug"], pts, HARPAZ_ASOF.isoformat())
            run["probe"] = {**pr.output, "cost_usd": pr.usage.cost_usd}
            run["usage"]["cost_usd"] = round(run["usage"]["cost_usd"] + pr.usage.cost_usd, 4)
            path.write_text(json.dumps(run, default=str))
        cand = run["candidates"][0] if run["candidates"] else {}
        bv = cand.get("verdict", {}).get("final_verdict", "FAILED")
        print(f'{c["truth"]} {c["drug"]:15} {c["event"][:28]:28} unblinded={c["verdict"]:17} blinded={bv:17} probe_today={run["probe"]["recognised_today"]}', flush=True)
        return {**c, "blinded_verdict": bv, "probe_today": run["probe"]["recognised_today"],
                "probe_as_of": run["probe"]["recognised_as_of_date"], "blind_cost_usd": run["usage"]["cost_usd"],
                "blind_run_file": f"data/backtest/runs/v2-blind/{slug}.json"}

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(one, pos + neg))
    flag = lambda v: v in ("VALIDATED_SIGNAL", "NEEDS_MORE_DATA")  # noqa: E731
    d = load()
    d["blinded"] = {
        "source": source_tag, "n_pairs": len(rows),
        "agreement": round(sum(1 for r in rows if r["verdict"] == r["blinded_verdict"]) / len(rows), 3),
        "unblinded": metrics([(r["truth"], flag(r["verdict"])) for r in rows]),
        "blinded": metrics([(r["truth"], flag(r["blinded_verdict"])) for r in rows]),
        "probe_accuracy": round(sum(1 for r in rows if (r["probe_today"] == "yes") == bool(r["truth"])) / len(rows), 3),
        "probe_yes_rate_pos": round(sum(1 for r in rows if r["truth"] and r["probe_today"] == "yes") / max(1, len(pos)), 3),
        "probe_yes_rate_neg": round(sum(1 for r in rows if not r["truth"] and r["probe_today"] == "yes") / max(1, len(neg)), 3),
        "cost_usd": round(sum(r["blind_cost_usd"] for r in rows), 2),
        "cases": rows,
        "note": "Blinded: drug, brand and event names replaced by tokens in everything the AI reads; literature search "
                "disabled. Synonyms inside label snippets may still leak. Probe: no data, no tools.",
    }
    save(d)
    print(json.dumps({k: v for k, v in d["blinded"].items() if k != "cases"}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--curated", action="store_true")
    ap.add_argument("--agent", type=int, default=0)
    ap.add_argument("--tag", default="v1-dev")
    ap.add_argument("--exclude", default=None)
    ap.add_argument("--blinded", type=int, default=0)
    a = ap.parse_args()
    if a.baseline:
        run_baseline()
    if a.curated:
        run_curated()
    if a.agent:
        run_agent(a.agent, a.tag, a.exclude)
    if a.blinded:
        run_blinded(a.blinded)
