import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from pyfolio import plotting, tears, timeseries


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def test_show_perf_stats_bootstrap_preserves_summary_columns_and_values():
    dates = pd.date_range("2024-01-02", periods=60, freq="B", tz="UTC")
    returns = pd.Series([0.002, -0.001, 0.003] * 20, index=dates)

    np.random.seed(0)
    expected = timeseries.perf_stats_bootstrap(returns)

    np.random.seed(0)
    stats = plotting.show_perf_stats(returns, bootstrap=True, return_df=True)

    assert list(stats.columns) == ["mean", "median", "5%", "95%"]
    assert not stats.isna().any().any()
    pct_stats = [stat for stat in plotting.STAT_FUNCS_PCT if stat in stats.index]
    assert pct_stats
    for col in stats.columns:
        for stat in pct_stats:
            assert isinstance(stats.loc[stat, col], str)
            assert stats.loc[stat, col].endswith("%")
            assert stats.loc[stat, col] != "nan%"
        assert isinstance(stats.loc["Sharpe ratio", col], float)
        assert np.isfinite(stats.loc["Sharpe ratio", col])
        assert stats.loc["Sharpe ratio", col] == pytest.approx(
            expected.loc["Sharpe ratio", col]
        )


def test_show_perf_stats_bootstrap_with_live_start_and_tear_sheet():
    dates = pd.date_range("2024-01-02", periods=60, freq="B", tz="UTC")
    returns = pd.Series([0.002, -0.001, 0.003] * 20, index=dates)

    np.random.seed(0)
    stats = plotting.show_perf_stats(
        returns,
        live_start_date=dates[30],
        bootstrap=True,
        return_df=True,
    )

    assert isinstance(stats.columns, pd.MultiIndex)
    assert list(stats.columns.levels[0]) == ["In-sample", "Out-of-sample", "All"]
    assert not stats.isna().any().any()

    np.random.seed(0)
    tears.create_returns_tear_sheet(returns, benchmark_rets=returns, bootstrap=True)


def test_bootstrap_report_pairs_alpha_and_beta_by_date_across_live_start():
    dates = pd.bdate_range("2024-01-02", periods=62, tz="UTC")
    market = pd.Series(np.random.default_rng(61).normal(0, 0.01, len(dates)), dates)
    returns = 0.5 * market.iloc[2:]
    # The benchmark starts earlier and is missing a date in the live period.
    benchmark = market.drop(returns.index[35])

    np.random.seed(0)
    stats = plotting.show_perf_stats(
        returns,
        benchmark,
        live_start_date=returns.index[30],
        bootstrap=True,
        return_df=True,
    )

    # Every resample of same-day pairs has a slope of 0.5 and zero intercept.
    np.testing.assert_allclose(stats.loc["Beta"].to_numpy(dtype=float), 0.5)
    np.testing.assert_allclose(stats.loc["Alpha"].to_numpy(dtype=float), 0, atol=1e-10)


def test_paired_bootstrap_uses_only_complete_observations():
    dates = pd.bdate_range("2024-01-02", periods=6)
    returns = pd.Series([0.01, 0.02, 0.03, np.nan, 0.05, 0.06], dates)
    factor = pd.Series([0.02, 0.1, 0.04, np.nan, 0.08], dates[[0, 4, 1, 2, 3]])

    def count_pairs(strategy, benchmark):
        np.testing.assert_array_equal(benchmark, 2 * strategy)
        assert strategy.notna().all()
        return len(strategy)

    samples = timeseries.calc_bootstrap(
        count_pairs, returns, factor_returns=factor, n_samples=10
    )

    np.testing.assert_array_equal(samples, np.full(10, 3))


def test_paired_bootstrap_with_no_overlap_reports_unavailable():
    dates = pd.bdate_range("2024-01-02", periods=4)
    returns = pd.Series([0.01, -0.02], dates[:2])
    factor = pd.Series([0.01, -0.02], dates[2:])

    samples = timeseries.calc_bootstrap(
        lambda strategy, benchmark: len(strategy),
        returns,
        factor_returns=factor,
        n_samples=3,
    )

    assert samples.shape == (3,)
    assert np.isnan(samples).all()
