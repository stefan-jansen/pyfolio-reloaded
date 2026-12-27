import pandas as pd
import pytest

from pyfolio.round_trips import extract_round_trips, gen_round_trip_stats


def completed_trade(portfolio_value=None):
    dates = pd.to_datetime(["2025-01-02", "2025-01-03"])
    fills = pd.DataFrame(
        {"amount": [1, -1], "price": [100.0, 120.0], "symbol": ["A", "A"]},
        index=dates,
    )
    return extract_round_trips(fills, portfolio_value=portfolio_value)


def test_round_trip_stats_explain_missing_portfolio_nav():
    trades = completed_trade()
    assert trades.loc[0, "pnl"] == pytest.approx(20.0)
    assert trades.loc[0, "rt_returns"] == pytest.approx(0.20)
    with pytest.raises(ValueError, match="portfolio_value"):
        gen_round_trip_stats(trades)


def test_round_trip_stats_preserve_portfolio_relative_return_with_nav():
    nav = pd.Series(1000.0, index=pd.to_datetime(["2025-01-02", "2025-01-03"]))
    trades = completed_trade(nav)
    stats = gen_round_trip_stats(trades)
    assert stats["returns"].loc[
        "Avg returns all round_trips", "All trades"
    ] == pytest.approx(0.02)
    assert stats["symbols"].loc["Avg returns all round_trips", "A"] == pytest.approx(
        0.02
    )


@pytest.mark.parametrize(
    "daily_nav, expected",
    [
        ([1000.0] * 5, [-0.01, 0.02, 0.03, 0.01, -0.02, -0.03]),
        (
            [1000.0, 1200.0, 800.0, 900.0, 2000.0],
            [-0.005, 0.025, 0.025, 0.005, -0.025, -0.025],
        ),
    ],
)
def test_shared_close_dates_keep_returns_with_each_trade(daily_nav, expected):
    dates = pd.bdate_range("2024-01-02", periods=5, tz="UTC")
    symbols = list("ABCDEF")
    # In symbol order the closing dates repeat out of chronological order.
    closes = dates[[4, 2, 1, 4, 2, 1]] + pd.Timedelta(hours=12)
    fills = pd.concat(
        [
            pd.DataFrame(
                {"symbol": symbol, "amount": [10, -10], "price": [10.0, price]},
                index=[dates[0], close],
            )
            for symbol, price, close in zip(symbols, [9, 12, 13, 11, 8, 7], closes)
        ]
    ).sort_index()
    nav = pd.Series(daily_nav, index=dates)
    trades = extract_round_trips(fills, portfolio_value=nav)

    # Each $100 trade has its own profit, even though each day's pair nets to zero.
    assert trades["symbol"].tolist() == symbols
    assert trades["close_dt"].tolist() == closes.tolist()
    assert trades["long"].all()
    assert trades["pnl"].tolist() == [-10, 20, 30, 10, -20, -30]
    assert trades["rt_returns"].tolist() == pytest.approx(
        [-0.1, 0.2, 0.3, 0.1, -0.2, -0.3]
    )
    assert trades["returns"].tolist() == pytest.approx(expected)
    stats = gen_round_trip_stats(trades)["symbols"]
    assert stats.loc["Avg returns all round_trips", symbols].tolist() == pytest.approx(
        expected
    )
