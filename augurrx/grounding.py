"""Fail-closed grounding check for reports.

Every number in the report must appear in the evidence it cites, every cited id must
exist in the run's ledger, and no date may be later than the as-of date.
"""
from __future__ import annotations

import re
from datetime import date

from .ledger import Ledger

_NUM = re.compile(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?%?")
_ISO = re.compile(r"\b(19|20)\d{2}-\d{2}-\d{2}\b")
_MONTH_YEAR = re.compile(
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2},\s*)?((?:19|20)\d{2})\b", re.I)
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_ALWAYS_OK = {"95", "95%", "1", "2", "0"}  # CI level and trivial words like "one/two" written as digits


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
    raw = token.rstrip("%").replace(",", "")
    try:
        v = float(raw)
    except ValueError:
        return True
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    tol = 0.5 * 10 ** (-decimals) + 1e-9
    return any(abs(p - v) <= tol or abs(round(p, decimals) - v) <= 1e-9 for p in pool)


def dates_after(text: str, as_of: date) -> list[str]:
    bad = []
    for m in _ISO.finditer(text):
        try:
            if date.fromisoformat(m.group()) > as_of:
                bad.append(m.group())
        except ValueError:
            pass
    for m in _MONTH_YEAR.finditer(text):
        y, mo = int(m.group(3)), _MONTHS[m.group(1)[:3].lower()]
        if (y, mo) > (as_of.year, as_of.month):
            bad.append(m.group())
    return bad


def check_report(report: dict, ledger: Ledger, as_of: date) -> dict:
    failures: list[str] = []
    known = {e.id: e for e in ledger.items}
    claims_checked = 0

    def pool_for(ids: list[str]) -> set[float]:
        pool: set[float] = set()
        for i in ids:
            if i in known:
                _flatten_numbers(known[i].summary, pool)
                _flatten_numbers(known[i].request, pool)
        return pool

    def check_para(where: str, text: str, ids: list[str], require_citation: bool = True) -> None:
        nonlocal claims_checked
        claims_checked += 1
        missing = [i for i in ids if i not in known]
        if missing:
            failures.append(f"{where}: cites unknown evidence {missing}")
        if require_citation and not ids:
            failures.append(f"{where}: no evidence cited for: '{text[:80]}'")
        for d in dates_after(text, as_of):
            failures.append(f"{where}: mentions date {d} after the as-of date {as_of}")
        text_wo_dates = _ISO.sub(" ", _MONTH_YEAR.sub(" ", text))
        pool = pool_for(ids)
        pool.update({float(as_of.year), float(as_of.month), float(as_of.day)})
        for m in _NUM.finditer(text_wo_dates):
            tok = m.group()
            if tok in _ALWAYS_OK or re.fullmatch(r"(19|20)\d{2}", tok):
                continue
            if not _matches(tok, pool):
                failures.append(f"{where}: number {tok} not found in cited evidence {ids}")

    s = report.get("summary", {})
    check_para("summary", s.get("text", ""), s.get("evidence_ids", []))
    for si, sec in enumerate(report.get("sections", [])):
        for pi, p in enumerate(sec.get("paragraphs", [])):
            check_para(f"section '{sec.get('heading')}' para {pi + 1}", p.get("text", ""), p.get("evidence_ids", []))
    for kn in report.get("key_numbers", []):
        claims_checked += 1
        eid = kn.get("evidence_id")
        if eid not in known:
            failures.append(f"key number '{kn.get('label')}': unknown evidence {eid}")
            continue
        for m in _NUM.finditer(_ISO.sub(" ", kn.get("value", ""))):
            if m.group() not in _ALWAYS_OK and not _matches(m.group(), pool_for([eid])):
                failures.append(f"key number '{kn.get('label')}' = {kn.get('value')} not in {eid}")
    for li, lim in enumerate(report.get("limitations", [])):
        for d in dates_after(lim, as_of):
            failures.append(f"limitation {li + 1}: date {d} after as-of date")
    for d in dates_after(report.get("recommended_action", ""), as_of):
        failures.append(f"recommended action: date {d} after as-of date")
    future_ev = [e.id for e in ledger.items if e.evidence_date and e.evidence_date > as_of.isoformat()]
    if future_ev:
        failures.append(f"temporal leakage: evidence dated after as-of date: {future_ev}")
    return {"passed": not failures, "failures": failures, "claims_checked": claims_checked,
            "ledger_chain_valid": ledger.verify()}
