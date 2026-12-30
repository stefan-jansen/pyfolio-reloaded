import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from pyfolio import tears
from pyfolio.utils import clip_returns_to_benchmark

DATES = pd.bdate_range("2020-01-01", periods=400, tz="UTC")
RETURNS = pd.Series(np.random.default_rng(42).normal(0, 0.01, 400), DATES)

# (strategy returns, benchmark returns, dates expected in the report)
PARTIAL_OVERLAPS = {
    "strategy_starts_first": (RETURNS[:300], RETURNS[50:], DATES[50:300]),
    "benchmark_starts_first": (RETURNS[50:], RETURNS[:300], DATES[50:300]),
    "strategy_skips_a_benchmark_date": (
        RETURNS.drop(DATES[100]),
        RETURNS[50:300],
        DATES[50:300].drop(DATES[100]),
    ),
}


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.mark.parametrize("case", PARTIAL_OVERLAPS)
def test_clip_returns_keeps_only_shared_dates(case):
    returns, benchmark, expected = PARTIAL_OVERLAPS[case]

    clipped = clip_returns_to_benchmark(returns, benchmark)

    pd.testing.assert_series_equal(clipped, RETURNS[expected], check_freq=False)


@pytest.mark.parametrize(
    "create",
    [
        tears.create_full_tear_sheet,
        tears.create_returns_tear_sheet,
        tears.create_simple_tear_sheet,
    ],
)
@pytest.mark.parametrize("case", PARTIAL_OVERLAPS)
def test_tear_sheets_accept_partly_overlapping_benchmark(case, create):
    returns, benchmark, _ = PARTIAL_OVERLAPS[case]

    create(returns, benchmark_rets=benchmark)

    assert plt.get_fignums()


def test_simple_tear_sheet_accepts_strategy_longer_than_benchmark():
    tears.create_simple_tear_sheet(RETURNS, benchmark_rets=RETURNS[50:300])

    assert plt.get_fignums()
