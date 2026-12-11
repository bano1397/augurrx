"""Tools the LLM agents may call. Every tool is bound to the run's drug and as_of
date: the model cannot choose a later date (temporal firewall at the tool layer).
Each call records an Evidence item and returns its id so the model can cite it."""
from __future__ import annotations

import json
from datetime import date, timedelta

from . import faers
from .context import RunContext
from .labels import label_as_of
from .literature import literature_as_of


def _schema(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


TOOL_DEFS = {
    "label_check": {
        "description": (
            "Search every US label (Drugs@FDA) for the run's drug that was in force on the as-of date for the given "
            "terms. Include synonyms and spelling variants (e.g. 'hepatic failure', 'liver failure', 'hepatotoxicity'). "
            "Returns which label versions were checked and matching snippets."
        ),
        "input_schema": _schema({"terms": {"type": "array", "items": {"type": "string"}}}, ["terms"]),
    },
    "literature_search": {
        "description": (
            "Search PubMed for papers available on or before the as-of date. Use a PubMed query string, "
            "e.g. 'atorvastatin AND (rhabdomyolysis OR myopathy)'."
        ),
        "input_schema": _schema({"query": {"type": "string"}}, ["query"]),
    },
    "case_series": {
        "description": (
            "Sample individual FAERS case reports for the drug and event as of the date: reporter type, seriousness, "
            "whether the drug is the primary suspect, co-suspect drugs, drug withdrawn (outcome after withdrawal is not coded), "
            "possible duplicates."
        ),
        "input_schema": _schema({"pts": {"type": "array", "items": {"type": "string"}}}, ["pts"]),
    },
    "reporting_trend": {
        "description": (
            "Cumulative report count and ROR at each quarter end up to the as-of date, plus new reports per quarter. "
            "Use it to see when the signal appeared and whether reporting spiked."
        ),
        "input_schema": _schema({"pts": {"type": "array", "items": {"type": "string"}}}, ["pts"]),
    },
    "comparator_disproportionality": {
        "description": (
            "Disproportionality of the same event for comparator drugs (e.g. other drugs for the same disease) as of "
            "the date. If comparators show a similar ROR, the disease itself may explain the signal."
        ),
        "input_schema": _schema(
            {"pts": {"type": "array", "items": {"type": "string"}},
             "comparators": {"type": "array", "items": {"type": "string"}}},
            ["pts", "comparators"],
        ),
    },
    "spike_test": {
        "description": (
            "Compare new FAERS reports per quarter before vs after a dated event (a publication, label change or "
            "news item) that is on or before the as-of date. A large after/before ratio suggests stimulated reporting."
        ),
        "input_schema": _schema(
            {"pts": {"type": "array", "items": {"type": "string"}},
             "event_date": {"type": "string", "description": "YYYY-MM-DD"}},
            ["pts", "event_date"],
        ),
    },
}


def tool_list(names: list[str]) -> list[dict]:
    # Not "strict": the combined grammar with our output schema is too large for the API.
    # run_tool() validates and clamps every argument itself.
    return [{"name": n, **TOOL_DEFS[n]} for n in names]


def run_tool(ctx: RunContext, name: str, args: dict) -> str:
    """Execute a tool and return a JSON string for the model (with the evidence id)."""
    pts = [p for p in args.get("pts", []) if isinstance(p, str)][:6]
    if name == "label_check":
        terms = [t for t in args.get("terms", []) if isinstance(t, str) and t.strip()][:12]
        outs, ids = [], []
        for drug in ctx.drugs[:3]:
            e = label_as_of(ctx.fda, ctx.ledger, drug, terms, ctx.as_of)
            ids.append(e.id)
            outs.append({**e.summary, "evidence_id": e.id, "labels_checked": [
                {k: v for k, v in lbl.items() if k != "url"} for lbl in e.summary["labels_checked"]]})
        ev = ctx.ledger.get(ids[-1])
        out = outs[0] if len(outs) == 1 else {"per_drug": outs}
    elif name == "literature_search":
        ev = literature_as_of(ctx.pubmed, ctx.ledger, str(args.get("query", ""))[:400], ctx.as_of)
        out = ev.summary
    elif name == "case_series":
        ev = faers.case_series(ctx.fda, ctx.ledger, ctx.drugs, pts, ctx.as_of, sample=20)
        out = {"aggregate": ev.summary["aggregate"], "cases": ev.summary["cases"][:12]}
    elif name == "reporting_trend":
        ev = faers.trend(ctx.fda, ctx.ledger, ctx.drugs, pts, ctx.as_of, quarters=8)
        out = ev.summary
    elif name == "comparator_disproportionality":
        comps = [c for c in args.get("comparators", []) if isinstance(c, str)][:4]
        rows = []
        for c in comps:
            e = faers.disproportionality(ctx.fda, ctx.ledger, [c], pts, ctx.as_of)
            rows.append({"drug": c, "evidence_id": e.id, "n": e.summary["a"], "ror": e.summary["ror"],
                         "ror_lo": e.summary["ror_lo"], "sdr": e.summary["sdr"]})
        ev = ctx.ledger.add("comparator_summary", {"pts": pts, "comparators": comps}, {"pts": pts, "comparators": rows},
                            "https://api.fda.gov/drug/event.json", json.dumps(rows), as_of=ctx.as_of.isoformat())
        out = ev.summary
    elif name == "spike_test":
        try:
            ed = date.fromisoformat(str(args.get("event_date")))
        except ValueError:
            return json.dumps({"error": "event_date must be YYYY-MM-DD"})
        if ed > ctx.as_of:
            return json.dumps({"error": f"event_date {ed} is after the as-of date {ctx.as_of}: not allowed"})
        tr = faers.trend(ctx.fda, ctx.ledger, ctx.drugs, pts, ctx.as_of, quarters=8)
        q = tr.summary["quarters"]
        before = [r["new_n"] for r in q[1:] if date.fromisoformat(r["date"]) <= ed]
        after = [r["new_n"] for r in q[1:] if date.fromisoformat(r["date"]) > ed]
        b = sum(before) / len(before) if before else 0.0
        a = sum(after) / len(after) if after else 0.0
        summary = {
            "pts": pts, "event_date": ed.isoformat(), "trend_evidence": tr.id,
            "mean_new_reports_per_quarter_before": round(b, 2),
            "mean_new_reports_per_quarter_after": round(a, 2),
            "after_to_before_ratio": round(a / b, 2) if b > 0 else None,
            "quarters_before": len(before), "quarters_after": len(after),
        }
        ev = ctx.ledger.add("spike_test", {"pts": pts, "event_date": ed.isoformat()}, summary,
                            tr.source_url, json.dumps(summary), as_of=ctx.as_of.isoformat(), evidence_date=ed.isoformat())
        out = summary
    else:
        return json.dumps({"error": f"unknown tool {name}"})
    ctx.tool_calls.append({"tool": name, "args": args, "evidence_id": ev.id})
    s = json.dumps({"evidence_id": ev.id, "result": out}, default=str)
    return s if len(s) <= 15000 else s[:15000] + " ...(truncated; cite the evidence_id for full data)"
