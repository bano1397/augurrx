"""Deterministic disproportionality statistics. No LLM ever computes or alters these numbers."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

# EudraVigilance SDR rule: lower bound of the ROR 95% CI > 1 and n >= 5
# (n >= 3 for substances under EU additional monitoring).
# Source: Potts et al. 2022 / EMA screening guidance, PMC8763735.
DEFAULT_MIN_CASES = 5


@dataclass(frozen=True)
class Disproportionality:
    a: int  # reports with drug AND event
    b: int  # drug, not event
    c: int  # event, not drug
    d: int  # neither
    ror: float | None
    ror_lo: float | None
    ror_hi: float | None
    prr: float | None
    chi2: float | None  # Yates-corrected
    ic: float | None  # BCPNN information component (log2)
    ic025: float | None  # approximate lower 95% credibility bound
    expected: float | None

    def to_dict(self) -> dict:
        return asdict(self)


def compute(a: int, n_drug: int, n_event: int, n_total: int) -> Disproportionality:
    """Build the 2x2 table from marginal counts and compute ROR, PRR, chi2 and IC."""
    if min(a, n_drug, n_event, n_total) < 0:
        raise ValueError("counts must be non-negative")
    if a > n_drug or a > n_event or n_drug > n_total or n_event > n_total:
        raise ValueError("inconsistent counts")
    b = n_drug - a
    c = n_event - a
    d = n_total - a - b - c
    if d < 0:
        raise ValueError("inconsistent counts: d < 0")

    ror = ror_lo = ror_hi = prr = chi2 = None
    if min(a, b, c, d) > 0:
        ror = (a * d) / (b * c)
        se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
        ror_lo = math.exp(math.log(ror) - 1.96 * se)
        ror_hi = math.exp(math.log(ror) + 1.96 * se)
        prr = (a / (a + b)) / (c / (c + d))
        n = a + b + c + d
        chi2 = n * max(0.0, abs(a * d - b * c) - n / 2) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d))

    expected = ic = ic025 = None
    if n_total > 0:
        expected = n_drug * n_event / n_total
        ic = math.log2((a + 0.5) / (expected + 0.5))
        # Norén et al. 2013 closed-form approximation of the lower 95% bound
        ic025 = ic - 3.3 * (a + 0.5) ** -0.5 - 2 * (a + 0.5) ** -1.5

    return Disproportionality(a, b, c, d, ror, ror_lo, ror_hi, prr, chi2, ic, ic025, expected)


def is_sdr(s: Disproportionality, min_cases: int = DEFAULT_MIN_CASES) -> bool:
    """Signal of disproportionate reporting (EudraVigilance-style)."""
    return s.ror_lo is not None and s.ror_lo > 1 and s.a >= min_cases


def is_sdr_mhra(s: Disproportionality) -> bool:
    """Evans/MHRA-style rule: PRR >= 2, chi2 >= 4, n >= 3."""
    return s.prr is not None and s.chi2 is not None and s.prr >= 2 and s.chi2 >= 4 and s.a >= 3
