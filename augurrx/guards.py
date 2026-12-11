"""Abuse guards for the public demo: input validation and a global daily AI spend cap."""
from __future__ import annotations

import os
import re

from . import db

DAILY_BUDGET_USD = float(os.getenv("AUGURRX_DAILY_BUDGET_USD", "8"))
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ,\-]{0,59}$")
_TERM = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ,'\^\-()/]{0,79}$")


class GuardError(ValueError):
    pass


def check_drug(name: str) -> str:
    name = (name or "").strip()
    if not _NAME.match(name):
        raise GuardError("drug must be a plain generic name (letters, digits, spaces, hyphens; max 60)")
    return name


def check_terms(terms: list[str], max_n: int = 6) -> list[str]:
    out = []
    for t in (terms or [])[:max_n]:
        t = (t or "").strip()
        if not _TERM.match(t):
            raise GuardError(f"invalid event term: {t[:40]!r}")
        out.append(t)
    if not out:
        raise GuardError("at least one event term is required")
    return out


def check_budget() -> None:
    spent = db.spend_today_usd()
    if spent >= DAILY_BUDGET_USD:
        raise GuardError(f"The public demo's daily AI budget is used up (${spent:.2f}). "
                         "Saved real runs still open instantly; live runs resume tomorrow (UTC).")
