from unittest import TestCase
from unittest.mock import patch
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from pyfolio.plotting import show_and_plot_top_positions, show_perf_stats


class TestPlotting(TestCase):
    def test_show_perf_stats_non_datetime_index_raises_type_error(self):
        returns = pd.Series([0.01, -0.02, 0.03])
        with pytest.raises(TypeError, match="returns.index must be a pd.DatetimeIndex"):
            show_perf_stats(returns)


@pytest.mark.parametrize("show_and_plot", [0, 1, 2])
@pytest.mark.parametrize("hide_positions", [False, True])
def test_top_positions_symbol_visibility(show_and_plot, hide_positions):
    dates = pd.bdate_range("2024-01-02", periods=4, tz="UTC")
    returns = pd.Series([0.01, -0.02, 0.03, 0.01], index=dates)
    positions = pd.DataFrame(
        {"ALPHAHELD": 0.4, "BETASHORT": -0.2, "cash": 0.8}, index=dates
    )
    original = positions.copy()
    fig, ax = plt.subplots()
    try:
        with patch("pyfolio.utils.display") as display:
            result = show_and_plot_top_positions(
                returns,
                positions,
                show_and_plot=show_and_plot,
                hide_positions=hide_positions,
                ax=ax,
            )
        tables = [call.args[0].data for call in display.call_args_list]
        if show_and_plot in (1, 2) and not hide_positions:
            assert len(tables) == 3
            assert any("ALPHAHELD" in table for table in tables)
            assert any("BETASHORT" in table for table in tables)
        else:
            assert not tables
        if show_and_plot in (0, 2):
            assert result is ax
            assert len(ax.lines) == 2
            if hide_positions:
                assert ax.get_legend() is None
            else:
                assert {
                    label.get_text() for label in ax.get_legend().get_texts()
                } == {"ALPHAHELD", "BETASHORT"}
        else:
            assert result is None
            assert not ax.lines
        pd.testing.assert_frame_equal(positions, original)
    finally:
        plt.close(fig)
