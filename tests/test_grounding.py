from datetime import date

from augurrx.grounding import check_report, dates_after
from augurrx.ledger import Ledger


def _ledger():
    L = Ledger("t")
    L.add("faers_disproportionality", {"as_of": "2024-09-30"}, {"a": 32, "ror": 6.5466, "ror_lo": 4.6179}, "u", "raw",
          as_of="2024-09-30")
    L.add("literature_as_of", {"q": "x"}, {"papers": [{"pmid": "38958939", "available_from": "2024-08-01"}]}, "u",
          "raw2", as_of="2024-09-30", evidence_date="2024-08-01")
    return L


def _report(text, ids, kn=None):
    return {"summary": {"text": text, "evidence_ids": ids}, "sections": [], "key_numbers": kn or [],
            "recommended_action": "", "limitations": []}


def test_grounded_report_passes():
    r = _report("There were 32 reports with ROR 6.55 (lower bound 4.62).", ["E1"],
                [{"label": "ROR", "value": "6.55", "evidence_id": "E1"}])
    out = check_report(r, _ledger(), date(2024, 9, 30))
    assert out["passed"], out["failures"]
    assert out["ledger_chain_valid"]


def test_invented_number_fails():
    out = check_report(_report("There were 45 reports.", ["E1"]), _ledger(), date(2024, 9, 30))
    assert not out["passed"] and "45" in out["failures"][0]


def test_unknown_evidence_fails():
    out = check_report(_report("There were 32 reports.", ["E9"]), _ledger(), date(2024, 9, 30))
    assert not out["passed"]


def test_uncited_paragraph_fails():
    out = check_report(_report("Signal looks strong.", []), _ledger(), date(2024, 9, 30))
    assert not out["passed"]


def test_future_date_is_temporal_leakage():
    out = check_report(_report("EMA concluded on 2025-06-06 that it is a side effect.", ["E1"]), _ledger(),
                       date(2024, 9, 30))
    assert not out["passed"] and any("after the as-of date" in f for f in out["failures"])
    assert dates_after("In June 2025 the EMA acted", date(2024, 9, 30)) == ["June 2025"]
    assert dates_after("published in July 2024", date(2024, 9, 30)) == []


def test_future_dated_evidence_in_ledger_fails():
    L = _ledger()
    L.add("literature_as_of", {}, {"x": 1}, "u", "r", evidence_date="2025-01-01")
    out = check_report(_report("There were 32 reports.", ["E1"]), L, date(2024, 9, 30))
    assert any("temporal leakage" in f for f in out["failures"])


def test_tampered_ledger_detected():
    L = _ledger()
    L.items[0].summary["a"] = 99
    assert L.verify() is False


# ---- regression tests from the audit (11 Dec) ----
def _l2012():
    L = Ledger("t")
    L.add("faers_disproportionality", {"as_of": "2012-12-31"}, {"a": 17, "ror": 2.63, "n_drug": 40}, "u", "r",
          as_of="2012-12-31")
    return L


def _r(text, ids=("E1",), **extra):
    return {"title": extra.get("title", "Assessment"), "summary": {"text": text, "evidence_ids": list(ids)},
            "sections": [], "key_numbers": [], "recommended_action": extra.get("action", ""),
            "limitations": extra.get("limitations", [])}


def test_bare_future_year_fails():
    out = check_report(_r("FDA added this to the label in 2015."), _l2012(), date(2012, 12, 31))
    assert not out["passed"]


def test_quarter_and_year_month_dates_checked():
    assert dates_after("Reports rose in Q1 2013.", date(2012, 12, 31)) == ["Q1 2013"]
    assert dates_after("by 2013-06", date(2012, 12, 31)) == ["2013-06"]
    assert dates_after("on June 6 2013", date(2012, 12, 31)) == ["June 6 2013"]
    assert dates_after("in 2011 and 2012", date(2012, 12, 31)) == []


def test_rounded_integer_does_not_match_decimal():
    out = check_report(_r("ROR was 3."), _l2012(), date(2012, 12, 31))
    assert not out["passed"]


def test_bare_95_is_not_free():
    assert not check_report(_r("95 cases were serious."), _l2012(), date(2012, 12, 31))["passed"]
    assert check_report(_r("ROR 2.63 (95% CI)."), _l2012(), date(2012, 12, 31))["passed"]


def test_title_action_limitations_are_checked():
    out = check_report(_r("There were 17 reports.", title="Confirmed in 2014, 8,888 cases",
                          action="Review 999 cases", limitations=["4,812 patients affected"]),
                       _l2012(), date(2012, 12, 31))
    assert not out["passed"] and len(out["failures"]) >= 3


def test_derived_percentage_allowed():
    assert check_report(_r("17 of 40 reports (43%)."), _l2012(), date(2012, 12, 31))["passed"]
