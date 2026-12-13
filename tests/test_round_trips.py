from parameterized import parameterized

from unittest import TestCase
from unittest.mock import patch

import matplotlib.pyplot as plt
from pandas import (
    Series,
    DataFrame,
    DatetimeIndex,
    date_range,
    Timedelta,
    read_csv,
    offsets,
)
from pandas.testing import assert_frame_equal

import os
import gzip

from pyfolio.round_trips import (
    extract_round_trips,
    add_closing_transactions,
    gen_round_trip_stats,
    _groupby_consecutive,
)
from pyfolio.tears import create_round_trip_tear_sheet


class RoundTripTestCase(TestCase):
    dates = date_range(start="2015-01-01", freq="D", periods=20)
    dates_intraday = date_range(
        start="2015-01-01", freq=offsets.BusinessHour(2), periods=8
    )

    @parameterized.expand(
        [
            (
                DataFrame(
                    data=[
                        [2, 10.0, "A"],
                        [2, 20.0, "A"],
                        [-2, 20.0, "A"],
                        [-2, 10.0, "A"],
                    ],
                    columns=["amount", "price", "symbol"],
                    index=dates_intraday[:4],
                ),
                DataFrame(
                    data=[
                        [4, 15.0, "A"],
                        [-4, 15.0, "A"],
                    ],
                    columns=["amount", "price", "symbol"],
                    index=dates_intraday[[0, 2]],
                ).rename_axis("dt", axis="index"),
            ),
            (
                DataFrame(
                    data=[
                        [2, 10.0, "A"],
                        [2, 20.0, "A"],
                        [2, 20.0, "A"],
                        [2, 10.0, "A"],
                    ],
                    columns=["amount", "price", "symbol"],
                    index=dates_intraday[[0, 1, 4, 5]],
                ),
                DataFrame(
                    data=[
                        [4, 15.0, "A"],
                        [4, 15.0, "A"],
                    ],
                    columns=["amount", "price", "symbol"],
                    index=dates_intraday[[0, 4]],
                ).rename_axis("dt", axis="index"),
            ),
        ]
    )
    def test_groupby_consecutive(self, transactions, expected):
        grouped_txn = _groupby_consecutive(transactions)
        assert_frame_equal(
            grouped_txn.sort_index(axis="columns"),
            expected.sort_index(axis="columns"),
        )

    @parameterized.expand(
        [
            # Simple round-trip
            (
                DataFrame(
                    data=[[2, 10.0, "A"], [-2, 15.0, "A"]],
                    columns=["amount", "price", "symbol"],
                    index=dates[:2],
                ),
                DataFrame(
                    data=[
                        [
                            dates[0],
                            dates[1],
                            Timedelta(days=1),
                            10.0,
                            0.5,
                            True,
                            "A",
                        ]
                    ],
                    columns=[
                        "open_dt",
                        "close_dt",
                        "duration",
                        "pnl",
                        "rt_returns",
                        "long",
                        "symbol",
                    ],
                    index=[0],
                ),
            ),
            # Round-trip with left-over txn that shouldn't be counted
            (
                DataFrame(
                    data=[[2, 10.0, "A"], [2, 15.0, "A"], [-9, 10.0, "A"]],
                    columns=["amount", "price", "symbol"],
                    index=dates[:3],
                ),
                DataFrame(
                    data=[
                        [
                            dates[0],
                            dates[2],
                            Timedelta(days=2),
                            -10.0,
                            -0.2,
                            True,
                            "A",
                        ]
                    ],
                    columns=[
                        "open_dt",
                        "close_dt",
                        "duration",
                        "pnl",
                        "rt_returns",
                        "long",
                        "symbol",
                    ],
                    index=[0],
                ),
            ),
            # Round-trip with sell that crosses 0 and should be split
            (
                DataFrame(
                    data=[[2, 10.0, "A"], [-4, 15.0, "A"], [3, 20.0, "A"]],
                    columns=["amount", "price", "symbol"],
                    index=dates[:3],
                ),
                DataFrame(
                    data=[
                        [
                            dates[0],
                            dates[1],
                            Timedelta(days=1),
                            10.0,
                            0.5,
                            True,
                            "A",
                        ],
                        [
                            dates[1],
                            dates[2],
                            Timedelta(days=1),
                            -10,
                            (-1.0 / 3),
                            False,
                            "A",
                        ],
                    ],
                    columns=[
                        "open_dt",
                        "close_dt",
                        "duration",
                        "pnl",
                        "rt_returns",
                        "long",
                        "symbol",
                    ],
                    index=[0, 1],
                ),
            ),
            # Round-trip that does not cross 0
            (
                DataFrame(
                    data=[[4, 10.0, "A"], [-2, 15.0, "A"], [2, 20.0, "A"]],
                    columns=["amount", "price", "symbol"],
                    index=dates[:3],
                ),
                DataFrame(
                    data=[
                        [
                            dates[0],
                            dates[1],
                            Timedelta(days=1),
                            10.0,
                            0.5,
                            True,
                            "A",
                        ]
                    ],
                    columns=[
                        "open_dt",
                        "close_dt",
                        "duration",
                        "pnl",
                        "rt_returns",
                        "long",
                        "symbol",
                    ],
                    index=[0],
                ),
            ),
            # Round-trip that does not cross 0 and has portfolio value
            (
                DataFrame(
                    data=[[4, 10.0, "A"], [-2, 15.0, "A"], [2, 20.0, "A"]],
                    columns=["amount", "price", "symbol"],
                    index=dates[:3],
                ),
                DataFrame(
                    data=[
                        [
                            dates[0],
                            dates[1],
                            Timedelta(days=1),
                            10.0,
                            0.5,
                            True,
                            "A",
                            0.1,
                        ]
                    ],
                    columns=[
                        "open_dt",
                        "close_dt",
                        "duration",
                        "pnl",
                        "rt_returns",
                        "long",
                        "symbol",
                        "returns",
                    ],
                    index=[0],
                ),
                Series([100.0, 100.0, 100.0], index=dates[:3]),
            ),
        ]
    )
    def test_extract_round_trips(self, transactions, expected, portfolio_value=None):
        round_trips = extract_round_trips(transactions, portfolio_value=portfolio_value)

        assert_frame_equal(
            round_trips.sort_index(axis="columns"),
            expected.sort_index(axis="columns"),
        )

    def test_add_closing_trades(self):
        dates = date_range(start="2015-01-01", periods=20)
        transactions = DataFrame(
            data=[[2, 10, "A"], [-5, 10, "A"], [-1, 10, "B"]],
            columns=["amount", "price", "symbol"],
            index=dates[:3],
        )
        positions = DataFrame(
            data=[[20, 10, 0], [-30, 10, 30], [-60, 0, 30]],
            columns=["A", "B", "cash"],
            index=dates[:3],
        )

        expected_ix = dates[:3].append(DatetimeIndex([dates[2] + Timedelta(seconds=1)]))
        expected = DataFrame(
            data=[
                ["A", 2, 10],
                ["A", -5, 10],
                ["B", -1, 10.0],
                [
                    "A",
                    3,
                    20.0,
                ],
            ],
            columns=["symbol", "amount", "price"],
            index=expected_ix,
        )

        transactions_closed = add_closing_transactions(positions, transactions)
        assert_frame_equal(transactions_closed, expected)

    def test_final_day_marks_follow_fills_and_preserve_trade_direction(self):
        dates = date_range("2024-01-02", periods=3, tz="UTC")
        earlier_fill = dates[0] + Timedelta(hours=15)
        final_fill = dates[-1] + Timedelta(hours=15, microseconds=123)
        transactions = DataFrame(
            {
                "symbol": ["B", "C", "A"],
                "amount": [5, -5, 10],
                "price": [50.0, 100.0, 100.0],
            },
            index=[final_fill, final_fill, earlier_fill],
        )
        positions = DataFrame(
            {
                "A": [1000.0, 1050.0, 1100.0],
                "B": [0.0, 0.0, 260.0],
                "C": [0.0, 0.0, -480.0],
                "cash": [0.0, 0.0, 250.0],
            },
            index=dates,
        )

        closed = add_closing_transactions(positions, transactions)
        trades = extract_round_trips(closed, portfolio_value=Series(1000.0, dates))
        by_symbol = trades.set_index("symbol")

        self.assertEqual(
            by_symbol["long"].to_dict(), {"A": True, "B": True, "C": False}
        )
        self.assertEqual(by_symbol.loc["B", "open_dt"], final_fill)
        self.assertEqual(by_symbol.loc["C", "open_dt"], final_fill)
        self.assertTrue(by_symbol["close_dt"].gt(final_fill).all())
        self.assertAlmostEqual(by_symbol.loc["B", "rt_returns"], 0.04)
        self.assertAlmostEqual(by_symbol.loc["C", "rt_returns"], 0.04)
        self.assertAlmostEqual(by_symbol.loc["B", "returns"], 0.01)
        self.assertAlmostEqual(by_symbol.loc["C", "returns"], 0.02)
        totals = gen_round_trip_stats(trades)["pnl"].loc["Total profit"].to_dict()
        self.assertEqual(
            totals, {"All trades": 130.0, "Short trades": 20.0, "Long trades": 110.0}
        )

    @parameterized.expand([("all_wins", 1), ("all_losses", -1)])
    def test_round_trip_report_renders_when_only_one_outcome_occurs(self, _, sign):
        dates = date_range("2024-01-02", periods=3, tz="UTC")
        fills = DataFrame(
            {
                "symbol": list("ABCDE"),
                "amount": [10, 5, -5, 4, -3],
                "price": [100.0, 50.0, 100.0, 50.0, 100.0],
            },
            index=[dates[0] + Timedelta(hours=15)]
            + [dates[-1] + Timedelta(hours=15)] * 4,
        )
        positions = DataFrame(
            {
                "A": [1000.0, 1050.0, 1000.0 + sign * 100],
                "B": [0.0, 0.0, 250.0 + sign * 10],
                "C": [0.0, 0.0, -500.0 + sign * 20],
                "D": [0.0, 0.0, 200.0 + sign * 12],
                "E": [0.0, 0.0, -300.0 + sign * 9],
                "cash": [2000.0] * 3,
            },
            index=dates,
        )
        self.addCleanup(plt.close, "all")

        with patch("pyfolio.round_trips.print_table") as print_table:
            figure = create_round_trip_tear_sheet(
                Series(0.0, dates),
                positions,
                fills,
                estimate_intraday=False,
                return_fig=True,
            )

        figure.canvas.draw()
        self.assertEqual(len(figure.axes), 5)
        probability_axis = figure.axes[1]
        self.assertFalse(probability_axis.lines)
        self.assertIn("Both", probability_axis.texts[0].get_text())
        pnl = next(
            call.args[0]
            for call in print_table.call_args_list
            if call.kwargs["name"] == "PnL stats"
        )
        self.assertEqual(
            pnl.loc["Total profit"].to_dict(),
            {
                "All trades": sign * 151,
                "Short trades": sign * 29,
                "Long trades": sign * 122,
            },
        )

    def test_txn_pnl_matches_round_trip_pnl(self):
        __location__ = os.path.realpath(
            os.path.join(os.getcwd(), os.path.dirname(__file__))
        )

        test_txn = read_csv(
            gzip.open(__location__ + "/test_data/test_txn.csv.gz"),
            index_col=0,
            parse_dates=True,
        )
        test_pos = read_csv(
            gzip.open(__location__ + "/test_data/test_pos.csv.gz"),
            index_col=0,
            parse_dates=True,
        )

        transactions_closed = add_closing_transactions(test_pos, test_txn)
        transactions_closed["txn_dollars"] = (
            transactions_closed.amount * -1.0 * transactions_closed.price
        )
        round_trips = extract_round_trips(transactions_closed)

        self.assertAlmostEqual(
            round_trips.pnl.sum(), transactions_closed.txn_dollars.sum()
        )
