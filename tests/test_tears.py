import functools
from pathlib import Path
import gzip
import inspect
import os
import warnings
from contextlib import contextmanager
from unittest import TestCase

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from numpy.testing import assert_allclose
from pandas import read_csv
from parameterized import parameterized

from pyfolio.tears import (
    create_full_tear_sheet,
    create_simple_tear_sheet,
    create_returns_tear_sheet,
    create_position_tear_sheet,
    create_txn_tear_sheet,
    create_round_trip_tear_sheet,
    create_interesting_times_tear_sheet,
)
from pyfolio.utils import to_utc, to_series


@contextmanager
def _cleanup_cm():
    orig_units_registry = matplotlib.units.registry.copy()
    try:
        with warnings.catch_warnings(), matplotlib.rc_context():
            yield
    finally:
        matplotlib.units.registry.clear()
        matplotlib.units.registry.update(orig_units_registry)
        plt.close("all")


def cleanup(style=None):
    """
    A decorator to ensure that any global state is reset before
    running a test.

    Parameters
    ----------
    style : str, dict, or list, optional
        The style(s) to apply.  Defaults to ``["classic",
        "_classic_test_patch"]``.
    """

    # If cleanup is used without arguments, *style* will be a callable, and we
    # pass it directly to the wrapper generator.  If cleanup if called with an
    # argument, it is a string naming a style, and the function will be passed
    # as an argument to what we return.  This is a confusing, but somewhat
    # standard, pattern for writing a decorator with optional arguments.

    def make_cleanup(func):
        if inspect.isgeneratorfunction(func):

            @functools.wraps(func)
            def wrapped_callable(*args, **kwargs):
                with _cleanup_cm(), matplotlib.style.context(style):
                    yield from func(*args, **kwargs)

        else:

            @functools.wraps(func)
            def wrapped_callable(*args, **kwargs):
                with _cleanup_cm(), matplotlib.style.context(style):
                    func(*args, **kwargs)

        return wrapped_callable

    if callable(style):
        result = make_cleanup(style)
        # Default of mpl_test_settings fixture and image_comparison too.
        style = ["classic", "_classic_test_patch"]
        return result
    else:
        return make_cleanup


class PositionsTestCase(TestCase):
    TEST_DATA = Path(__file__).parent / "test_data"
    # __location__ = os.path.realpath(
    #     os.path.join(os.getcwd(), os.path.dirname(__file__))
    # )

    test_returns = read_csv(
        gzip.open(TEST_DATA / "test_returns.csv.gz"),
        index_col=0,
        parse_dates=True,
    )
    test_returns = to_series(to_utc(test_returns))
    test_txn = to_utc(
        read_csv(
            gzip.open(TEST_DATA / "test_txn.csv.gz"),
            index_col=0,
            parse_dates=True,
        )
    )
    test_pos = to_utc(
        read_csv(
            gzip.open(TEST_DATA / "test_pos.csv.gz"),
            index_col=0,
            parse_dates=True,
        )
    )

    @parameterized.expand(
        [
            ({},),
            ({"slippage": 1},),
            ({"live_start_date": test_returns.index[-20]},),
            ({"round_trips": True},),
            ({"hide_positions": True},),
            ({"cone_std": 1},),
            ({"bootstrap": True},),
        ]
    )
    @cleanup
    def test_create_full_tear_sheet_breakdown(self, kwargs):
        create_full_tear_sheet(
            self.test_returns,
            positions=self.test_pos,
            transactions=self.test_txn,
            benchmark_rets=self.test_returns,
            **kwargs,
        )

    @parameterized.expand(
        [
            ({},),
            ({"slippage": 1},),
            ({"live_start_date": test_returns.index[-20]},),
        ]
    )
    @cleanup
    def test_create_simple_tear_sheet_breakdown(self, kwargs):
        create_simple_tear_sheet(
            self.test_returns,
            positions=self.test_pos,
            transactions=self.test_txn,
            **kwargs,
        )

    @parameterized.expand(
        [
            ({},),
            ({"live_start_date": test_returns.index[-20]},),
            ({"cone_std": 1},),
            ({"bootstrap": True},),
        ]
    )
    @cleanup
    def test_create_returns_tear_sheet_breakdown(self, kwargs):
        create_returns_tear_sheet(
            self.test_returns, benchmark_rets=self.test_returns, **kwargs
        )

    @parameterized.expand(
        [
            ({},),
            ({"hide_positions": True},),
            ({"show_and_plot_top_pos": 0},),
            ({"show_and_plot_top_pos": 1},),
        ]
    )
    @cleanup
    def test_create_position_tear_sheet_breakdown(self, kwargs):
        create_position_tear_sheet(self.test_returns, self.test_pos, **kwargs)

    @parameterized.expand(
        [
            (
                "short",
                {"Hedge": "Utilities"},
                {"Utilities": [-0.2, -0.1, -1 / 6, -0.05]},
            ),
            ("long", {"Long": "Utilities"}, {"Utilities": [0, 0.4, 1 / 3, 0.15]}),
            (
                "offsetting",
                pd.Series({"Hedge": "Utilities", "Long": "Utilities"}),
                {"Utilities": [-0.2, 0.3, 1 / 6, 0.1]},
            ),
            (
                "complete",
                {"Hedge": "Utilities", "Long": "Utilities", "Core": "Other"},
                {"Utilities": [-0.2, 0.3, 1 / 6, 0.1], "Other": [1.2, 0.5, -1 / 6, 0]},
            ),
            ("empty", {}, {}),
        ]
    )
    @cleanup
    def test_sector_allocations_use_full_portfolio_value(self, name, mapping, expected):
        """Missing sector labels must not change weights of the known holdings."""
        dates = pd.bdate_range("2024-01-02", periods=8, tz="UTC")
        returns = pd.Series(
            [0.01, -0.02, 0.03, -0.04, 0.02, 0.01, -0.01, 0.02], index=dates
        )
        # NAV is 1000, 1000, 1200, 2000 on each block of four dates.
        positions = pd.DataFrame(
            {
                "Hedge": [-200.0, -100.0, -200.0, -100.0] * 2,
                "Core": [1200.0, 500.0, -200.0, 0.0] * 2,
                "Long": [0.0, 400.0, 400.0, 300.0] * 2,
                "cash": [0.0, 200.0, 1200.0, 1800.0] * 2,
            },
            index=dates,
        )
        original_positions = positions.copy(deep=True)
        original_returns = returns.copy(deep=True)
        original_mapping = mapping.copy()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            fig = create_position_tear_sheet(
                returns,
                positions,
                sector_mappings=mapping,
                estimate_intraday=False,
                return_fig=True,
            )
            fig.canvas.draw()

        sector_axes = [
            ax
            for ax in fig.axes
            if ax.get_title() == "Sector allocation over time"
        ]
        assert len(sector_axes) == bool(expected)
        if expected:
            lines = {line.get_label(): line for line in sector_axes[0].lines}
            assert set(lines) == set(expected)
            for sector, weights in expected.items():
                # Converted data exposes masked points as NaN for the assertion.
                assert_allclose(lines[sector].get_ydata(orig=False), weights * 2)

        unmapped = set(positions.columns) - set(mapping.keys()) - {"cash"}
        mapping_warnings = [
            str(w.message) for w in caught if "no sector mapping" in str(w.message)
        ]
        assert len(mapping_warnings) == bool(unmapped)
        if unmapped:
            assert all(symbol in mapping_warnings[0] for symbol in unmapped)
        pd.testing.assert_frame_equal(positions, original_positions)
        pd.testing.assert_series_equal(returns, original_returns)
        if isinstance(mapping, pd.Series):
            pd.testing.assert_series_equal(mapping, original_mapping)
        else:
            assert mapping == original_mapping

    @parameterized.expand(
        [
            ({},),
            ({"unadjusted_returns": test_returns},),
        ]
    )
    @cleanup
    def test_create_txn_tear_sheet_breakdown(self, kwargs):
        create_txn_tear_sheet(self.test_returns, self.test_pos, self.test_txn, **kwargs)

    @parameterized.expand(
        [
            ({},),
            ({"sector_mappings": {}},),
        ]
    )
    @cleanup
    def test_create_round_trip_tear_sheet_breakdown(self, kwargs):
        create_round_trip_tear_sheet(
            self.test_returns, self.test_pos, self.test_txn, **kwargs
        )

    @parameterized.expand(
        [
            ({},),
            ({"legend_loc": 1},),
        ]
    )
    @cleanup
    def test_create_interesting_times_tear_sheet_breakdown(self, kwargs):
        create_interesting_times_tear_sheet(
            self.test_returns, self.test_returns, **kwargs
        )
