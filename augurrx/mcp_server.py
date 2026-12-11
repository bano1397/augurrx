"""AugurRx as an MCP server (Streamable HTTP, stateless): lets any AI agent use the
point-in-time pharmacovigilance tools and drive a full assessment."""
from __future__ import annotations

import os
from datetime import date

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import db, faers, guards, pipeline
from .context import default_cache
from .labels import label_as_of as _label_as_of
from .ledger import Ledger
from .literature import PubMed, literature_as_of as _lit
from .openfda import OpenFDA

MAX_MCP_CALLS_PER_DAY = int(os.getenv("AUGURRX_MAX_MCP_CALLS", "3000"))  # all tools, all callers
PUBLIC_URL = os.getenv("AUGURRX_PUBLIC_URL", "https://augurrx.vercel.app")

mcp = MCPServer(
    name="augurrx",
    title="AugurRx — point-in-time drug-safety signal tools",
    description="FAERS disproportionality, label and literature checks restricted to an as-of date, "
                "and full agentic signal assessments with a grounded, cited report.",
    instructions=(
        "All tools take an as_of date (YYYY-MM-DD) and only use data available on or before it. "
        "Use disproportionality for statistics, label_as_of and literature_as_of for validation evidence, "
        "and start_assessment + advance_assessment for a full Validator/Skeptic/Writer investigation."
    ),
    website_url=PUBLIC_URL,
    version="0.1.0",
)


def _safe(fn):
    """Return {'error': reason} for bad input instead of an opaque tool failure."""
    import functools

    @functools.wraps(fn)
    def wrapper(*a, **k):
        if db.hit_rate_limit(f"mcp-calls:{date.today().isoformat()}", MAX_MCP_CALLS_PER_DAY):
            raise ToolError("Daily limit for AugurRx MCP tool calls reached. Try again tomorrow.")
        try:
            return fn(*a, **k)
        except (ValueError, guards.GuardError) as e:
            raise ToolError(str(e)[:300]) from e  # returned to the client with isError: true
    return wrapper


def _d(s: str) -> date:
    d = date.fromisoformat(s)
    if d > date.today() or d < date(2005, 1, 1):
        raise ValueError("as_of must be between 2005-01-01 and today")
    return d


@mcp.tool(description="Reporting odds ratio, PRR, chi-squared and IC for a drug and MedDRA event terms in FAERS, "
                      "counting only reports received on or before as_of.")
@_safe
def disproportionality(drug: str, event_terms: list[str], as_of: str) -> dict:
    led = Ledger("mcp")
    ev = faers.disproportionality(OpenFDA(cache=default_cache()), led, [guards.check_drug(drug)],
                                  guards.check_terms(event_terms), _d(as_of))
    return {"evidence_hash": ev.hash, "source": ev.source_url, **ev.summary}


@mcp.tool(description="Cumulative FAERS reports and ROR at each quarter end up to as_of (shows when a signal appeared).")
@_safe
def reporting_trend(drug: str, event_terms: list[str], as_of: str, quarters: int = 8) -> dict:
    led = Ledger("mcp")
    ev = faers.trend(OpenFDA(cache=default_cache()), led, [guards.check_drug(drug)], guards.check_terms(event_terms),
                     _d(as_of), max(2, min(quarters, 16)))
    return ev.summary


@mcp.tool(description="Search the US labels (Drugs@FDA) in force on as_of for the given terms; returns matching snippets.")
@_safe
def label_as_of(drug: str, terms: list[str], as_of: str) -> dict:
    led = Ledger("mcp")
    ev = _label_as_of(OpenFDA(cache=default_cache()), led, guards.check_drug(drug), [t[:80] for t in terms[:12]], _d(as_of))
    return ev.summary


@mcp.tool(description="PubMed search restricted to papers available on or before as_of.")
@_safe
def literature_as_of(query: str, as_of: str) -> dict:
    led = Ledger("mcp")
    ev = _lit(PubMed(cache=default_cache()), led, query[:400], _d(as_of))
    return ev.summary


@mcp.tool(description="Start a full AugurRx signal assessment (Validator, Skeptic, rule check, grounded report). "
                      "Returns a run id; call advance_assessment repeatedly until status is AWAIT_HUMAN.")
@_safe
def start_assessment(drug: str, event_terms: list[str], as_of: str) -> dict:
    drug, terms = guards.check_drug(drug), guards.check_terms(event_terms)
    guards.check_budget()
    if db.hit_rate_limit(f"mcp-start:{date.today().isoformat()}", 10):
        return {"error": "daily limit for MCP-started assessments reached; try again tomorrow (UTC)"}
    run = pipeline.new_run([drug], _d(as_of), [terms], screen=False, label="mcp")
    db.save_run(run)
    return {"run_id": run["id"], "status": run["status"], "view": f"{PUBLIC_URL}/runs/{run['id']}"}


@mcp.tool(description="Run the next step of an assessment (each step takes up to a few minutes). Returns progress, "
                      "and the verdict and report summary once ready. A human approves in the web app.")
@_safe
def advance_assessment(run_id: str) -> dict:
    run = db.load_run(run_id)
    if not run:
        return {"error": "run not found"}
    if run.get("label") != "mcp":
        return {"error": "only assessments started through MCP can be advanced here; use the web app"}
    if run["status"] == "INVESTIGATE":
        guards.check_budget()
    if run["status"] in ("SCREEN", "INVESTIGATE") and db.try_lock(run_id):
        try:
            run = pipeline.advance(run, cache=default_cache())
            db.save_run(run)
        finally:
            db.unlock(run_id)
    out = {"run_id": run_id, "status": run["status"], "view": f"{PUBLIC_URL}/runs/{run_id}", "error": run.get("error")}
    out["candidates"] = [{
        "event_terms": c["pts"], "n": c["stats"]["a"], "ror": c["stats"]["ror"], "ror_lo": c["stats"]["ror_lo"],
        "verdict": c.get("verdict"), "grounding_passed": (c.get("grounding") or {}).get("passed"),
        "report_summary": (c.get("report") or {}).get("summary", {}).get("text"),
    } for c in run["candidates"]]
    return out
