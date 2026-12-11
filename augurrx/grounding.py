"""Fail-closed grounding check for reports.

Every number in the report must appear (at the precision shown) in the evidence it cites,
every cited id must exist in the run's ledger, and no date or year may be later than the
as-of date. Title, summary, sections, key numbers, recommended action and limitations
are all checked.
"""
from __future__ import annotations

import re
from datetime import date

from .ledger import Ledger

_NUM = re.compile(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?%?")
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_MON = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
# Date-like expressions, most specific first. Each returns (year, month) for the leakage check.
_DATE_PATTERNS = [
    (re.compile(r"\b((?:19|20)\d{2})[-/](\d{1,2})[-/](\d{1,2})\b"), lambda m: (int(m[1]), int(m[2]))),
    (re.compile(r"\b(\d{1,2})\s+" + _MON + r"\s+((?:19|20)\d{2})\b", re.I), lambda m: (int(m[3]), _MONTHS[m[2][:3].lower()])),
    (re.compile(r"\b" + _MON + r"\s+(\d{1,2}),?\s+((?:19|20)\d{2})\b", re.I), lambda m: (int(m[3]), _MONTHS[m[1][:3].lower()])),
    (re.compile(r"\b" + _MON + r"\s+((?:19|20)\d{2})\b", re.I), lambda m: (int(m[2]), _MONTHS[m[1][:3].lower()])),
    (re.compile(r"\b((?:19|20)\d{2})\s+" + _MON + r"\b", re.I), lambda m: (int(m[1]), _MONTHS[m[2][:3].lower()])),
    (re.compile(r"\b((?:19|20)\d{2})[-/](\d{1,2})\b"), lambda m: (int(m[1]), int(m[2]))),
    (re.compile(r"\bQ([1-4])\s*((?:19|20)\d{2})\b", re.I), lambda m: (int(m[2]), 3 * int(m[1]))),
    (re.compile(r"\b((?:19|20)\d{2})\s*Q([1-4])\b", re.I), lambda m: (int(m[1]), 3 * int(m[2]))),
]
_YEAR = re.compile(r"(?<![\d.,])((?:19|20)\d{2})(?![\d.,%])")
_ALWAYS_OK = {"95%", "0", "1", "2"}  # 95% CI wording and trivial counts


def _flatten_numbers(obj, out: set[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
    elif isinstance(obj, str):
        for m in _NUM.finditer(obj):
            try:
                out.add(float(m.group().rstrip("%").replace(",", "")))
            except ValueError:
                pass
    elif isinstance(obj, dict):
        for v in obj.values():
            _flatten_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _flatten_numbers(v, out)


def _matches(token: str, pool: set[float]) -> bool:
    """Exact match at the precision shown: integers must equal a pool value exactly;
    decimals must equal a pool value rounded to the same number of places.
    Percentages may also be a ratio x/y of two pool values (e.g. '55% (11 of 20)')."""
    is_pct = token.endswith("%")
    raw = token.rstrip("%").replace(",", "")
    try:
        v = float(raw)
    except ValueError:
        return True
    decimals = len(raw.split(".")[1]) if "." in raw else 0

    def half_up(p: float, nd: int) -> float:
        return round(p + (1e-9 if p >= 0 else -1e-9), nd)  # 42.5 -> 43, as people write it

    def same(p: float) -> bool:
        return p == v if decimals == 0 else half_up(p, decimals) == v

    if any(same(p) for p in pool):
        return True
    if is_pct:
        small = [p for p in pool if 0 < p <= 1e6][:400]
        for x in small:
            for y in small:
                if y and x <= y and half_up(100 * x / y, decimals) == v:
                    return True
        if any(0 < p <= 1 and half_up(100 * p, decimals) == v for p in pool):
            return True
    return False


def dates_after(text: str, as_of: date) -> list[str]:
    """Every date-like expression (or bare year) in the text that is later than as_of."""
    bad, spans = [], []
    for rx, ym in _DATE_PATTERNS:
        for m in rx.finditer(text):
            if any(s <= m.start() < e for s, e in spans):
                continue
            spans.append(m.span())
            try:
                y, mo = ym(m)
            except (KeyError, ValueError):
                continue
            if (y, mo) > (as_of.year, as_of.month):
                bad.append(m.group())
    for m in _YEAR.finditer(text):
        if any(s <= m.start() < e for s, e in spans):
            continue
        if int(m[1]) > as_of.year:
            bad.append(m.group())
    return bad


def _strip_dates(text: str) -> str:
    for rx, _ in _DATE_PATTERNS:
        text = rx.sub(" ", text)
    return _YEAR.sub(" ", text)


def check_report(report: dict, ledger: Ledger, as_of: date) -> dict:
    failures: list[str] = []
    known = {e.id: e for e in ledger.items}
    claims_checked = 0
    everything: set[float] = set()
    for e in ledger.items:
        _flatten_numbers(e.summary, everything)
        _flatten_numbers(e.request, everything)

    def pool_for(ids: list[str]) -> set[float]:
        pool: set[float] = set()
        for i in ids:
            if i in known:
                _flatten_numbers(known[i].summary, pool)
                _flatten_numbers(known[i].request, pool)
        return pool

    def check_text(where: str, text: str, ids: list[str] | None, require_citation: bool = True) -> None:
        nonlocal claims_checked
        claims_checked += 1
        if ids is not None:
            missing = [i for i in ids if i not in known]
            if missing:
                failures.append(f"{where}: cites unknown evidence {missing}")
            if require_citation and not ids:
                failures.append(f"{where}: no evidence cited for: '{text[:80]}'")
        for d in dates_after(text, as_of):
            failures.append(f"{where}: mentions '{d}', which is after the as-of date {as_of}")
        pool = pool_for(ids) if ids else set(everything)
        for m in _NUM.finditer(_strip_dates(text)):
            tok = m.group()
            if tok in _ALWAYS_OK:
                continue
            if not _matches(tok, pool):
                failures.append(f"{where}: number {tok} not found in {'cited evidence ' + str(ids) if ids else 'the evidence ledger'}")

    check_text("title", report.get("title", ""), None, require_citation=False)
    s = report.get("summary", {})
    check_text("summary", s.get("text", ""), s.get("evidence_ids", []))
    for sec in report.get("sections", []):
        for pi, p in enumerate(sec.get("paragraphs", [])):
            check_text(f"section '{sec.get('heading')}' para {pi + 1}", p.get("text", ""), p.get("evidence_ids", []))
    for kn in report.get("key_numbers", []):
        eid = kn.get("evidence_id")
        if eid not in known:
            claims_checked += 1
            failures.append(f"key number '{kn.get('label')}': unknown evidence {eid}")
            continue
        check_text(f"key number '{kn.get('label')}'", f"{kn.get('label', '')} {kn.get('value', '')}", [eid])
    check_text("recommended action", report.get("recommended_action", ""), None, require_citation=False)
    for li, lim in enumerate(report.get("limitations", [])):
        check_text(f"limitation {li + 1}", lim, None, require_citation=False)
    future_ev = [e.id for e in ledger.items if e.evidence_date and e.evidence_date > as_of.isoformat()]
    if future_ev:
        failures.append(f"temporal leakage: evidence dated after as-of date: {future_ev}")
    return {"passed": not failures, "failures": failures, "claims_checked": claims_checked,
            "ledger_chain_valid": ledger.verify()}
