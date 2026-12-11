"""AugurRx HTTP API (FastAPI). On Vercel this file is the Python function behind /api/*."""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Local development only: read .env if present (Vercel injects env vars itself).
_env = ROOT / ".env"
if _env.exists() and not os.getenv("VERCEL"):
    for _line in _env.read_text().splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _k, _v = _line.split("=", 1)
            if _v.strip() and not os.getenv(_k.strip()):
                os.environ[_k.strip()] = _v.strip()

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from typing import Literal  # noqa: E402

from pydantic import BaseModel, Field, field_validator  # noqa: E402

from contextlib import asynccontextmanager  # noqa: E402

from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402

from augurrx import db, guards, pipeline  # noqa: E402
from augurrx.mcp_server import mcp  # noqa: E402
from augurrx.samples import SAMPLES  # noqa: E402

# MCP over Streamable HTTP, stateless (fits serverless). Public, read-only data tools; no secrets are exposed,
# so DNS-rebinding protection (meant for local servers) is disabled for the hosted endpoint.
_mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp", stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


@asynccontextmanager
async def lifespan(_app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="AugurRx API", version="0.1.0", lifespan=lifespan)

# Saved real runs shipped with the repo (so sample cases open instantly and survive key expiry).
try:
    db.seed_from_dir(str(ROOT / "data" / "runs"))
except Exception as _e:  # never block startup on seeding
    print("seed skipped:", _e)

MAX_RUNS_PER_IP_PER_DAY = int(os.getenv("AUGURRX_MAX_RUNS_PER_IP", "6"))
MAX_OPENS_PER_IP_PER_DAY = int(os.getenv("AUGURRX_MAX_OPENS_PER_IP", "300"))  # free: no AI cost
FAERS_MIN_DATE = date(2005, 1, 1)


def _cache():
    from augurrx.context import default_cache

    return default_cache()


class RunIn(BaseModel):
    drugs: list[str] = Field(min_length=1, max_length=3)
    as_of: date
    focus_pts: list[list[str]] = Field(default_factory=list, max_length=3)
    screen: bool = True
    blinded: bool = False
    sample_id: str | None = Field(default=None, max_length=40)

    @field_validator("drugs")
    @classmethod
    def _drugs(cls, v: list[str]) -> list[str]:
        return [guards.check_drug(d) for d in v]

    @field_validator("as_of")
    @classmethod
    def _as_of(cls, v: date) -> date:
        if v < FAERS_MIN_DATE or v > date.today():
            raise ValueError(f"as_of must be between {FAERS_MIN_DATE} and today")
        return v


class DecisionIn(BaseModel):
    reviewer: str = Field(min_length=1, max_length=80)
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=1000)


def _public(run: dict) -> dict:
    """Never expose stack traces publicly."""
    r = dict(run)
    r["events"] = [{k: v for k, v in e.items() if k != "trace"} for e in run.get("events", [])]
    return r


@app.get("/api/health")
def health():
    return {"ok": True, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "claude_key": bool(os.getenv("ANTHROPIC_API_KEY")), "openfda_key": bool(os.getenv("OPENFDA_API_KEY")),
            "database": "postgres" if (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")) else "sqlite"}


@app.get("/api/samples")
def samples():
    """Samples plus the latest completed real run for each (so judges can open one instantly)."""
    return [{**{k: v for k, v in s.items() if k != "outcome"},
             "saved_run_id": db.latest_finished_run(s["id"], original_only=True)} for s in SAMPLES]


@app.post("/api/samples/{sample_id}/open")
def sample_open(sample_id: str, request: Request):
    """Give each visitor their own copy of a saved real run (no AI cost), so their decision and
    reveal don't change what other visitors see. The copy records which run it replays."""
    ip = (request.headers.get("x-forwarded-for") or request.client.host or "local").split(",")[0].strip()
    if db.hit_rate_limit(f"open:{ip}:{date.today().isoformat()}", MAX_OPENS_PER_IP_PER_DAY):
        raise HTTPException(429, "Too many saved-run copies today from this address. Try again tomorrow.")
    src_id = db.latest_finished_run(sample_id, original_only=True)
    src = db.load_run(src_id) if src_id else None
    if not src:
        raise HTTPException(404, "no saved run for this sample yet")
    import uuid

    run = json.loads(json.dumps(src))
    run.update(id=uuid.uuid4().hex[:12], replay_of=src["id"], status="AWAIT_HUMAN", decision=None,
               updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    db.save_run(run)
    return {"id": run["id"], "replay_of": src["id"]}


@app.get("/api/samples/{sample_id}/outcome")
def sample_outcome(sample_id: str, run_id: str):
    """The regulator outcome is revealed only for a run that already has a human decision."""
    s = next((x for x in SAMPLES if x["id"] == sample_id), None)
    run = db.load_run(run_id)
    if not s or not run or run.get("label") != sample_id:
        raise HTTPException(404, "not found")
    if run["status"] != "DONE":
        raise HTTPException(409, "decide first: the outcome is revealed only after the human decision")
    return s["outcome"]


@app.get("/api/runs")
def runs_list(limit: int = 20):
    return db.list_runs(min(max(limit, 1), 50), hide_labels=frozenset(s["id"] for s in SAMPLES))


@app.post("/api/runs")
def runs_create(body: RunIn, request: Request):
    ip = (request.headers.get("x-forwarded-for") or request.client.host or "local").split(",")[0].strip()
    bucket = f"{ip}:{date.today().isoformat()}"
    if db.hit_rate_limit(bucket, MAX_RUNS_PER_IP_PER_DAY):
        raise HTTPException(429, "Daily limit for new live investigations reached. Try the sample cases.")
    try:
        body.focus_pts = [guards.check_terms(p) for p in body.focus_pts]
        guards.check_budget()
    except guards.GuardError as e:
        raise HTTPException(422 if "term" in str(e) else 429, str(e)) from e
    label = body.sample_id if body.sample_id in {s["id"] for s in SAMPLES} else None
    run = pipeline.new_run(body.drugs, body.as_of, body.focus_pts, body.blinded, body.screen, label=label)
    db.save_run(run)
    return _public(run)


@app.get("/api/runs/{run_id}")
def runs_get(run_id: str):
    run = db.load_run(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    return _public(run)


@app.post("/api/runs/{run_id}/advance")
def runs_advance(run_id: str):
    run = db.load_run(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    if run["status"] in ("AWAIT_HUMAN", "DONE", "FAILED"):
        return _public(run)
    if run["status"] == "INVESTIGATE":
        try:
            guards.check_budget()
        except guards.GuardError as e:
            raise HTTPException(429, str(e)) from e
    if not db.try_lock(run_id):
        return JSONResponse({**_public(run), "busy": True}, status_code=202)
    try:
        run = db.load_run(run_id)  # reload under the lock: never repeat a step another request just finished
        if run["status"] not in ("SCREEN", "INVESTIGATE"):
            return _public(run)
        # Record the attempt before the paid step starts, so a step killed by the platform timeout
        # still counts toward the per-step cap of 2 attempts.
        pipeline.count_attempt(run)
        db.save_run(run)
        run = pipeline.advance(run, cache=_cache(), counted=True)
        db.save_run(run)
    finally:
        db.unlock(run_id)
    return _public(run)


@app.post("/api/runs/{run_id}/decision")
def runs_decide(run_id: str, body: DecisionIn):
    run = db.load_run(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    if not body.reviewer.strip():
        raise HTTPException(422, "reviewer name is required")
    if run.get("seed") and not run.get("replay_of"):
        raise HTTPException(409, "This is a shared saved run. Open the sample to get your own copy, then decide.")
    try:
        run = pipeline.decide(run, body.reviewer.strip(), body.decision, body.note)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    db.save_run(run)
    return _public(run)


@app.get("/api/backtest")
def backtest():
    p = ROOT / "data" / "backtest" / "results.json"
    if not p.exists():
        raise HTTPException(404, "backtest results not generated yet")
    return json.loads(p.read_text())


# --- A2A (Agent2Agent) JSON-RPC endpoint: the free point-in-time data tools, no AI cost --------------
A2A_TOOLS = ("disproportionality", "reporting_trend", "label_as_of", "literature_as_of")
A2A_HELP = (
    "AugurRx A2A endpoint. Send message/send with a data part: "
    '{"kind": "data", "data": {"tool": "disproportionality", "arguments": {"drug": "semaglutide", '
    '"event_terms": ["OPTIC ISCHAEMIC NEUROPATHY"], "as_of": "2024-09-30"}}}. '
    f"Tools: {', '.join(A2A_TOOLS)}. Every tool only uses data available on or before as_of. "
    "Full Validator/Skeptic assessments are available over MCP at https://augurrx.vercel.app/api/mcp."
)


def _a2a_reply(req_id, parts: list[dict]) -> JSONResponse:
    import uuid

    return JSONResponse({"jsonrpc": "2.0", "id": req_id, "result": {
        "kind": "message", "role": "agent", "messageId": uuid.uuid4().hex, "parts": parts}})


def _a2a_error(req_id, code: int, message: str) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})


@app.post("/api/a2a")
async def a2a(request: Request):
    """Minimal A2A v0.3 server: message/send with a data part {tool, arguments} returns the tool's result
    as a data part; plain text gets usage instructions."""
    from mcp.server.mcpserver.exceptions import ToolError

    from augurrx import mcp_server

    try:
        body = await request.json()
    except Exception:
        return _a2a_error(None, -32700, "Parse error")
    req_id = body.get("id") if isinstance(body, dict) else None
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return _a2a_error(req_id, -32600, "Invalid Request")
    if body.get("method") != "message/send":
        return _a2a_error(req_id, -32601, "Method not found (supported: message/send)")
    parts = ((body.get("params") or {}).get("message") or {}).get("parts") or []
    call = next((p.get("data") for p in parts if isinstance(p, dict) and p.get("kind") == "data"), None)
    if not isinstance(call, dict):
        return _a2a_reply(req_id, [{"kind": "text", "text": A2A_HELP}])
    if call.get("tool") not in A2A_TOOLS:
        return _a2a_error(req_id, -32602, f"Unknown or unsupported tool. {A2A_HELP}")
    args = call.get("arguments") or {}
    if not isinstance(args, dict):
        return _a2a_error(req_id, -32602, "arguments must be an object")
    try:
        result = getattr(mcp_server, call["tool"])(**args)
    except ToolError as e:
        return _a2a_error(req_id, -32602, str(e))
    except TypeError:
        return _a2a_error(req_id, -32602, f"Invalid arguments for {call['tool']}. {A2A_HELP}")
    except Exception:  # upstream outage (openFDA/PubMed) etc.: never a bare 500
        return _a2a_error(req_id, -32603, "Upstream data source unavailable; try again shortly.")
    return _a2a_reply(req_id, [{"kind": "data", "data": result}])


@app.get("/api/mcp")
def mcp_get():
    """Stateless JSON-response MCP has no server-to-client stream; answer GET at once instead of
    holding a serverless function open."""
    return JSONResponse({"error": "Use POST with JSON-RPC (MCP Streamable HTTP)."}, status_code=405,
                        headers={"Allow": "POST"})


# Mounted last so the routes above take precedence; serves POST /api/mcp
app.mount("/api", _mcp_app)
