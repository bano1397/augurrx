"""Run state machine. Each call to `advance()` executes ONE step and returns the new state,
so a serverless request never has to run the whole investigation (Vercel's 300 s limit).

States: SCREEN -> (per candidate: VALIDATE -> CHALLENGE -> RESOLVE -> WRITE) -> AWAIT_HUMAN -> DONE
Any unrecoverable error -> FAILED (the ledger and partial results are kept).
"""
from __future__ import annotations

import traceback
import uuid
from datetime import date, datetime, timezone
from typing import Callable

from . import faers
from .agents import apply_rubric, challenge, validate, write_report
from .context import RunContext
from .grounding import check_report
from .ledger import Ledger

# A small, curated list of rare serious events that deserve case review even with very
# few reports. This is our own short list of rare, serious event types; it is NOT EMA's official
# Designated Medical Event (DME) or Important Medical Event (IME) list.
# Classic rare, serious, typically drug-induced reactions. Deliberately excludes every event in our own
# evaluation cases (audit finding: including them would let hindsight into the rule).
DESIGNATED_MEDICAL_EVENTS = {
    "TOXIC EPIDERMAL NECROLYSIS", "STEVENS-JOHNSON SYNDROME", "AGRANULOCYTOSIS", "APLASTIC ANAEMIA",
    "ACUTE HEPATIC FAILURE", "HEPATIC FAILURE", "TORSADE DE POINTES", "ANAPHYLACTIC SHOCK",
    "PROGRESSIVE MULTIFOCAL LEUKOENCEPHALOPATHY", "PANCREATITIS NECROTISING", "RHABDOMYOLYSIS",
}

# Very common, non-specific terms that are not useful as signal candidates.
NON_SPECIFIC = {
    "DRUG INEFFECTIVE", "OFF LABEL USE", "PRODUCT USE ISSUE", "NO ADVERSE EVENT", "INAPPROPRIATE SCHEDULE OF PRODUCT "
    "ADMINISTRATION", "INCORRECT DOSE ADMINISTERED", "WRONG TECHNIQUE IN PRODUCT USAGE PROCESS", "PRODUCT DOSE OMISSION ISSUE",
    "INTENTIONAL PRODUCT USE ISSUE", "EXTRA DOSE ADMINISTERED", "DEVICE USE ERROR", "INJECTION SITE PAIN",
    "PRODUCT STORAGE ERROR", "ACCIDENTAL EXPOSURE TO PRODUCT", "THERAPY INTERRUPTED", "DRUG DOSE OMISSION BY DEVICE",
}

MAX_CANDIDATES = 3


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_run(drugs: list[str], as_of: date, focus_pts: list[list[str]] | None = None, blinded: bool = False,
            screen: bool = True, label: str | None = None) -> dict:
    return {
        "id": uuid.uuid4().hex[:12],
        "label": label,
        "drugs": [d.strip().lower() for d in drugs],
        "as_of": as_of.isoformat(),
        "focus_pts": focus_pts or [],
        "screen": screen,
        "blinded": blinded,
        "status": "SCREEN",
        "step": 0,
        "candidates": [],
        "cursor": {"candidate": 0, "phase": "VALIDATE"},
        "events": [],
        "ledger": [],
        "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cost_usd": 0.0, "agent_seconds": 0.0},
        "decision": None,
        "error": None,
        "created_at": now(),
        "updated_at": now(),
    }


def _ctx(run: dict, cache=None) -> RunContext:
    return RunContext.create(run["id"], run["drugs"], date.fromisoformat(run["as_of"]), cache=cache,
                             blinded=run["blinded"], ledger=Ledger.from_list(run["id"], run["ledger"]))


def _add_usage(run: dict, res) -> None:
    u = run["usage"]
    u["input_tokens"] += res.usage.input_tokens
    u["output_tokens"] += res.usage.output_tokens
    u["cache_read_tokens"] += res.usage.cache_read_tokens
    u["cost_usd"] = round(u["cost_usd"] + res.usage.cost_usd, 4)
    u["agent_seconds"] = round(u["agent_seconds"] + res.usage.seconds, 1)


def _screen(run: dict, ctx: RunContext, emit) -> None:
    from .openfda import date_clause, drug_clause

    field = faers.drug_field(ctx.fda, ctx.drugs, ctx.as_of)
    n_drug, _ = ctx.fda.event_total(f"{drug_clause(ctx.drugs, field)} AND {date_clause(ctx.as_of)}")
    if n_drug == 0:
        run["candidates"] = []
        run["status"] = "AWAIT_HUMAN"
        emit({"type": "info", "message": f"No FAERS reports found for {', '.join(ctx.drugs)} as of {run['as_of']} "
                                         "(check the generic name). Nothing to investigate."})
        return
    cands: list[dict] = []
    seen: set[str] = set()
    for pts in run["focus_pts"]:
        ev = faers.disproportionality(ctx.fda, ctx.ledger, ctx.drugs, pts, ctx.as_of)
        cands.append({"pts": pts, "evidence_id": ev.id, "stats": ev.summary, "focus": True,
                      "dme": any(p.upper() in DESIGNATED_MEDICAL_EVENTS for p in pts)})
        seen.update(p.upper() for p in pts)
        emit({"type": "candidate", "pts": pts, "evidence_id": ev.id, "sdr": ev.summary["sdr"]})
    if run["screen"] and len(cands) < MAX_CANDIDATES:
        sc = faers.screen(ctx.fda, ctx.ledger, ctx.drugs, ctx.as_of, top_n=60)
        emit({"type": "screen", "evidence_id": sc.id, "terms": len(sc.summary["terms"])})
        scored = []
        for t in sc.summary["terms"]:
            pt = t["pt"]
            if pt in seen or pt in NON_SPECIFIC:
                continue
            ev = faers.disproportionality(ctx.fda, ctx.ledger, ctx.drugs, [pt], ctx.as_of)
            s = ev.summary
            dme = pt in DESIGNATED_MEDICAL_EVENTS
            if s["sdr"] or (dme and s["a"] >= 1):
                scored.append((1 if dme else 0, s["ror_lo"] or 0, pt, ev))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        for dme, _, pt, ev in scored[: MAX_CANDIDATES - len(cands)]:
            cands.append({"pts": [pt], "evidence_id": ev.id, "stats": ev.summary, "focus": False, "dme": bool(dme)})
            emit({"type": "candidate", "pts": [pt], "evidence_id": ev.id, "sdr": ev.summary["sdr"]})
    run["candidates"] = cands
    run["status"] = "INVESTIGATE" if cands else "AWAIT_HUMAN"
    if not cands:
        emit({"type": "info", "message": "No statistical candidates met the screening rule as of this date."})


def _investigate(run: dict, ctx: RunContext, emit) -> None:
    cur = run["cursor"]
    cand = run["candidates"][cur["candidate"]]
    phase = cur["phase"]
    if phase == "VALIDATE":
        res = validate(ctx, cand, on_event=emit)
        cand["validator_1"] = res.output
        cur["phase"] = "CHALLENGE"
    elif phase == "CHALLENGE":
        res = challenge(ctx, cand, cand["validator_1"], on_event=emit)
        cand["skeptic"] = res.output
        cand["fatal_codes"] = [o["code"] for o in res.output["objections"] if o["severity"] == "fatal"]
        cur["phase"] = "RESOLVE" if res.output["objections"] else "VERDICT"
        if cur["phase"] == "VERDICT":
            cand["validator_final"] = cand["validator_1"]
    elif phase == "RESOLVE":
        res = validate(ctx, cand, objections=cand["skeptic"]["objections"], prior=cand["validator_1"], on_event=emit)
        cand["validator_final"] = res.output
        cur["phase"] = "VERDICT"
    if phase in ("VALIDATE", "CHALLENGE", "RESOLVE"):
        _add_usage(run, res)
    if cur["phase"] == "VERDICT":
        rub = apply_rubric(cand, cand["validator_final"], {e.id for e in ctx.ledger.items})
        cand["verdict"] = rub
        emit({"type": "verdict", "pts": cand["pts"], **rub})
        cur["phase"] = "WRITE"
        return
    if phase == "WRITE":
        final = {**cand["validator_final"], **cand["verdict"]}
        objections = cand.get("skeptic", {}).get("objections", [])
        res = write_report(ctx, cand, final, objections, on_event=emit)
        _add_usage(run, res)
        g = check_report(res.output, ctx.ledger, ctx.as_of)
        if not g["passed"]:
            emit({"type": "grounding_failed", "failures": g["failures"][:8]})
            res2 = write_report(ctx, cand, final, objections, feedback=g["failures"][:15], on_event=emit)
            _add_usage(run, res2)
            g = check_report(res2.output, ctx.ledger, ctx.as_of)
            res = res2
        cand["report"] = res.output
        cand["grounding"] = g
        emit({"type": "grounding", "pts": cand["pts"], "passed": g["passed"], "claims_checked": g["claims_checked"]})
        if cur["candidate"] + 1 < len(run["candidates"]):
            cur["candidate"] += 1
            cur["phase"] = "VALIDATE"
        else:
            run["status"] = "AWAIT_HUMAN"


def _attempt_key(run: dict) -> str:
    return f'{run["status"]}:{run["cursor"]["candidate"]}:{run["cursor"]["phase"]}'


def count_attempt(run: dict) -> None:
    """Count an attempt at the current step (call and persist before running it)."""
    attempts = run.setdefault("attempts", {})
    key = _attempt_key(run)
    attempts[key] = attempts.get(key, 0) + 1


def advance(run: dict, cache=None, on_event: Callable[[dict], None] | None = None, counted: bool = False) -> dict:
    """Execute one step of the run in place and return it."""
    if run["status"] in ("AWAIT_HUMAN", "DONE", "FAILED"):
        return run

    def emit(e: dict) -> None:
        e = {"t": now(), **e}
        run["events"].append(e)
        if on_event:
            on_event(e)

    if not counted:
        count_attempt(run)
    if run["attempts"][_attempt_key(run)] > 2:
        run["status"] = "FAILED"
        run["error"] = "This step failed twice; stopped to avoid repeated cost."
        emit({"type": "error", "message": run["error"]})
        run["updated_at"] = now()
        return run
    ctx = _ctx(run, cache)
    try:
        if run["status"] == "SCREEN":
            emit({"type": "step", "name": "Detector: screening FAERS as of " + run["as_of"]})
            _screen(run, ctx, emit)
        elif run["status"] == "INVESTIGATE":
            c = run["candidates"][run["cursor"]["candidate"]]
            emit({"type": "step", "name": f"{run['cursor']['phase'].title()}: {', '.join(c['pts'])}"})
            _investigate(run, ctx, emit)
    except Exception as e:  # keep the partial work; never pretend success
        run["status"] = "FAILED"
        run["error"] = f"{type(e).__name__}: {e}"
        emit({"type": "error", "message": run["error"], "trace": traceback.format_exc()[-1500:]})
    run["ledger"] = ctx.ledger.to_list()
    run["step"] += 1
    run["updated_at"] = now()
    return run


def decide(run: dict, reviewer: str, decision: str, note: str = "") -> dict:
    if run["status"] != "AWAIT_HUMAN":
        raise ValueError("run is not awaiting a human decision")
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be approve or reject")
    blocked = [c["pts"] for c in run["candidates"] if c.get("grounding") and not c["grounding"]["passed"]]
    if decision == "approve" and blocked:
        raise ValueError(f"cannot approve: ungrounded report(s) for {blocked}")
    led = Ledger.from_list(run["id"], run["ledger"])
    run["decision"] = {"reviewer": reviewer[:80], "decision": decision, "note": note[:1000], "at": now(),
                       "ledger_head": led.items[-1].hash if led.items else None}
    run["status"] = "DONE"
    run["updated_at"] = now()
    return run
