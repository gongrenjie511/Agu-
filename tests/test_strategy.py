import pandas as pd

from backtester import Backtester
from config import BacktestConfig


def make_data(rows: list[tuple[str, float, float, float, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])


def make_config(**kwargs) -> BacktestConfig:
    params = {
        "symbol": "300750",
        "entry_date": "2024-01-01",
        "end_date": "2024-01-10",
        "buy_fee_rate": 0.0,
        "sell_fee_rate": 0.0,
        "stamp_tax_rate": 0.0,
        "slippage_rate": 0.0,
    }
    params.update(kwargs)
    return BacktestConfig(**params)


def test_add1_triggered_at_5_percent_drop() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 99, 100, 95, 96),
        ]
    )
    result = Backtester(make_config(), data).run()
    assert (result.trades["lot_type"] == "T_ADD_1").any()


def test_add2_triggered_at_7_percent_drop() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 98, 99, 93, 94),
        ]
    )
    result = Backtester(make_config(), data).run()
    assert (result.trades["lot_type"] == "T_ADD_2").any()


def test_t_lot_sells_when_profit_reaches_4_percent() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 99, 99, 95, 96),
            ("2024-01-03", 96, 98.8, 96, 98),
        ]
    )
    result = Backtester(make_config(), data).run()
    sells = result.trades[(result.trades["action"] == "SELL") & (result.trades["lot_type"] == "T_ADD_1")]
    assert len(sells) == 1
    assert float(sells.iloc[0]["price"]) == 98.8


def test_final_target_clears_all_positions() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 100, 120, 99, 119),
        ]
    )
    result = Backtester(make_config(), data).run()
    assert int(result.summary["final_holding_shares"]) == 0
    assert "final target take profit" in set(result.trades["reason"])


def test_max_capital_blocks_add() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 99, 99, 95, 96),
        ]
    )
    result = Backtester(make_config(max_capital=90000), data).run()
    assert not (result.trades["lot_type"] == "T_ADD_1").any()
    assert "blocked by risk control" in result.daily_records.iloc[-1]["note"]


def test_end_to_end_summary_fields() -> None:
    data = make_data(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 99, 98.8, 95, 98),
        ]
    )
    result = Backtester(make_config(), data).run()
    assert not result.trades.empty
    assert not result.daily_records.empty
    for key in ("total_pnl", "max_capital_used", "max_drawdown", "final_total_equity"):
        assert key in result.summary
