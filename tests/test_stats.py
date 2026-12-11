import math

import pytest

from augurrx.stats import compute, is_sdr, is_sdr_mhra


def test_hand_calculated_table():
    # a=10 b=90 c=40 d=860  (N=1000, drug=100, event=50)
    s = compute(a=10, n_drug=100, n_event=50, n_total=1000)
    assert (s.a, s.b, s.c, s.d) == (10, 90, 40, 860)
    assert s.ror == pytest.approx(10 * 860 / (90 * 40))  # 2.3889
    se = math.sqrt(1 / 10 + 1 / 90 + 1 / 40 + 1 / 860)
    assert s.ror_lo == pytest.approx(math.exp(math.log(s.ror) - 1.96 * se))
    assert s.prr == pytest.approx((10 / 100) / (40 / 900))  # 2.25
    assert s.expected == pytest.approx(5.0)
    assert s.ic == pytest.approx(math.log2(10.5 / 5.5))


def test_semaglutide_naion_dec2024_matches_research_run():
    # Counts recorded from openFDA on 18 Nov 2026 (receivedate <= 2024-12-31)
    a, b, c, d = 60, 40934, 2373, 18667397
    s = compute(a=a, n_drug=a + b, n_event=a + c, n_total=a + b + c + d)
    assert round(s.ror, 2) == 11.53
    assert round(s.ror_lo, 2) == 8.92
    assert is_sdr(s)


def test_zero_cell_gives_no_ratio_but_ic_exists():
    s = compute(a=0, n_drug=50, n_event=20, n_total=10_000)
    assert s.ror is None and s.prr is None
    assert s.ic is not None and s.ic < 0
    assert not is_sdr(s)


def test_sdr_needs_minimum_cases():
    s = compute(a=2, n_drug=20, n_event=30, n_total=1_000_000)
    assert s.ror_lo is not None and s.ror_lo > 1
    assert not is_sdr(s)  # n < 5
    assert is_sdr(s, min_cases=2)
    assert not is_sdr_mhra(s)  # n < 3


@pytest.mark.parametrize("args", [(5, 4, 10, 100), (5, 10, 4, 100), (1, 200, 10, 100), (-1, 1, 1, 1)])
def test_inconsistent_counts_rejected(args):
    with pytest.raises(ValueError):
        compute(*args)
