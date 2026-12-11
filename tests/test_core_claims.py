"""Tests for the claims AugurRx makes: the date cut-off, the tamper-evident ledger, input guards,
and the public judge flow (open a saved run -> decide -> reveal), all offline."""
from datetime import date

import pytest

from augurrx import guards
from augurrx.ledger import Ledger
from augurrx.literature import parse_pubmed_date
from augurrx.openfda import date_clause


# --- Point-in-time cut-off -------------------------------------------------------------------------

def test_faers_queries_stop_at_as_of_date():
    assert date_clause(date(2024, 9, 30)).endswith("TO 20240930]")
    assert date_clause(date(2024, 9, 30)).startswith("receivedate:[")


@pytest.mark.parametrize("raw,earliest,latest", [
    ("2024", date(2024, 1, 1), date(2024, 12, 31)),
    ("2024 Feb", date(2024, 2, 1), date(2024, 2, 29)),
    ("2024 Jul 3", date(2024, 7, 3), date(2024, 7, 3)),
    ("2024/07/03 00:00", date(2024, 7, 3), date(2024, 7, 3)),
])
def test_partial_pubmed_dates_never_leak_forward(raw, earliest, latest):
    assert parse_pubmed_date(raw) == earliest
    assert parse_pubmed_date(raw, latest=True) == latest


# --- Evidence ledger -----------------------------------------------------------------------------

def _ledger():
    L = Ledger("t")
    L.add("faers_disproportionality", {"as_of": "2024-09-30"}, {"a": 32, "ror": 6.55}, "u1", "raw1", as_of="2024-09-30")
    L.add("label_as_of", {"as_of": "2024-09-30"}, {"found": False}, "u2", "raw2", as_of="2024-09-30")
    return L


def test_ledger_verifies_and_round_trips():
    L = _ledger()
    assert L.verify()
    assert Ledger.from_list("t", L.to_list()).verify()


def test_ledger_detects_edited_evidence():
    rows = _ledger().to_list()
    rows[0]["summary"]["a"] = 99  # someone changes a number after the fact
    assert not Ledger.from_list("t", rows).verify()


def test_ledger_detects_removed_evidence():
    rows = _ledger().to_list()
    assert not Ledger.from_list("t", rows[1:]).verify()


# --- Input guards --------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["", "a" * 61, 'semaglutide" OR x', "drug;drop", "<script>"])
def test_bad_drug_names_rejected(bad):
    with pytest.raises(guards.GuardError):
        guards.check_drug(bad)


def test_good_inputs_pass():
    assert guards.check_drug(" semaglutide ") == "semaglutide"
    assert guards.check_terms(["OPTIC ISCHAEMIC NEUROPATHY"]) == ["OPTIC ISCHAEMIC NEUROPATHY"]
    with pytest.raises(guards.GuardError):
        guards.check_terms([])


# --- Public API judge flow (offline, throwaway SQLite) -------------------------------------------

def _seed_run(db, run_id="seed00000001"):
    db.save_run({
        "id": run_id, "status": "AWAIT_HUMAN", "label": "naion", "seed": True, "drugs": ["semaglutide"],
        "as_of": "2024-09-30", "step": 3, "cursor": {"candidate": 0, "phase": "DONE"}, "events": [], "ledger": [],
        "usage": {"cost_usd": 0.5},
        "candidates": [{"pts": ["OPTIC ISCHAEMIC NEUROPATHY"], "grounding": {"passed": True},
                        "verdict": {"final_verdict": "VALIDATED_SIGNAL"}}],
    })
    return run_id


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    import api.index as api
    from augurrx import db

    _seed_run(db)
    with TestClient(api.app) as c:
        yield c, db


def test_judge_flow_open_decide_reveal(client):
    c, _ = client
    r = c.post("/api/samples/naion/open")
    assert r.status_code == 200
    copy_id = r.json()["id"]
    assert r.json()["replay_of"] == "seed00000001"
    # The outcome stays hidden until a human decides.
    assert c.get(f"/api/samples/naion/outcome?run_id={copy_id}").status_code == 409
    d = c.post(f"/api/runs/{copy_id}/decision", json={"reviewer": "Test", "decision": "approve"})
    assert d.status_code == 200 and d.json()["status"] == "DONE"
    assert c.get(f"/api/samples/naion/outcome?run_id={copy_id}").json()["truth"] == "positive"
    # A run can only be decided once.
    assert c.post(f"/api/runs/{copy_id}/decision", json={"reviewer": "T", "decision": "reject"}).status_code == 409


def test_shared_saved_run_cannot_be_decided(client):
    c, _ = client
    r = c.post("/api/runs/seed00000001/decision", json={"reviewer": "Someone", "decision": "approve"})
    assert r.status_code == 409


def test_public_list_hides_samples_and_replays(client):
    c, db = client
    db.save_run({"id": "livesample01", "status": "AWAIT_HUMAN", "label": "naion", "drugs": ["semaglutide"],
                 "as_of": "2024-09-30", "candidates": [{"pts": ["X"]}], "ledger": [], "events": [], "usage": {}})
    db.save_run({"id": "liveother001", "status": "AWAIT_HUMAN", "label": None, "drugs": ["metformin"],
                 "as_of": "2020-01-01", "candidates": [{"pts": ["X"]}], "ledger": [], "events": [], "usage": {}})
    listed = {x["id"] for x in c.get("/api/runs").json()}
    assert "livesample01" not in listed and "liveother001" in listed
    ids = {x["id"] for x in c.get("/api/runs").json()}
    assert "seed00000001" not in ids
    assert all(not x.get("replay_of") for x in c.get("/api/runs").json())


def test_saved_runs_do_not_count_toward_daily_ai_budget(client):
    _, db = client
    assert db.spend_today_usd() == 0.0


def test_bad_run_requests_rejected(client):
    c, _ = client
    assert c.post("/api/runs", json={"drugs": ["x;y"], "as_of": "2024-01-01"}).status_code == 422
    assert c.post("/api/runs", json={"drugs": ["semaglutide"], "as_of": "2099-01-01"}).status_code == 422


def test_mcp_get_answers_immediately(client):
    c, _ = client
    assert c.get("/api/mcp").status_code == 405


def test_mcp_tool_errors_are_flagged(client):
    c, _ = client
    r = c.post("/api/mcp", headers={"accept": "application/json, text/event-stream"}, json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "disproportionality",
                   "arguments": {"drug": "semaglutide", "event_terms": ["NAION"], "as_of": "2099-01-01"}}})
    res = r.json()["result"]
    assert res["isError"] is True
    assert "as_of" in res["content"][0]["text"]
