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
    "benchmark_skips_a_strategy_date": (
        RETURNS,
        RETURNS.drop(DATES[100]),
        DATES.delete(100),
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


def test_returns_tear_sheet_uses_shared_dates_for_rolling_volatility():
    benchmark = RETURNS.iloc[50:] / 2

    figure = tears.create_returns_tear_sheet(
        RETURNS.iloc[:300], benchmark_rets=benchmark, return_fig=True
    )

    axes = next(
        ax for ax in figure.axes if ax.get_title() == "Rolling volatility (6-month)"
    )
    strategy_volatility, benchmark_volatility = axes.lines[:2]
    assert len(strategy_volatility.get_ydata()) == 250
    np.testing.assert_allclose(
        benchmark_volatility.get_ydata(), strategy_volatility.get_ydata() / 2
    )


def test_full_tear_sheet_stress_charts_use_shared_event_dates():
    dates = pd.bdate_range("2014-01-01", periods=len(RETURNS), tz="UTC")
    returns = RETURNS.set_axis(dates)
    missing = pd.Timestamp("2014-10-13", tz="UTC")
    benchmark = (returns.loc["2014-06-01":] / 2).drop(missing)

    tears.create_full_tear_sheet(returns, benchmark_rets=benchmark)

    axes = {
        ax.get_title(): ax for num in plt.get_fignums() for ax in plt.figure(num).axes
    }
    assert "Apr14" not in axes
    october = pd.bdate_range("2014-10-01", "2014-10-31", tz="UTC").drop(missing)
    strategy_line, benchmark_line = axes["Oct14"].lines
    np.testing.assert_allclose(
        strategy_line.get_ydata(), (1 + returns.loc[october]).cumprod() - 1
    )
    np.testing.assert_allclose(
        benchmark_line.get_ydata(), (1 + returns.loc[october] / 2).cumprod() - 1
    )


@pytest.mark.parametrize(
    "create",
    [
        tears.create_full_tear_sheet,
        tears.create_returns_tear_sheet,
        tears.create_simple_tear_sheet,
    ],
)
def test_tear_sheet_explains_why_disjoint_dates_cannot_be_compared(create):
    with pytest.raises(
        ValueError, match="strategy and benchmark must share at least one date"
    ):
        create(RETURNS.iloc[:200], benchmark_rets=RETURNS.iloc[200:])
