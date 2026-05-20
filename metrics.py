"""Portfolio and trade metric calculations."""

from __future__ import annotations

import pandas as pd

from config import BacktestConfig, round_money, round_rate
from strategy import LotType, StrategyState, TradeAction


def build_summary(
    config: BacktestConfig,
    state: StrategyState,
    daily_records: pd.DataFrame,
    actual_entry_date: str,
    actual_end_date: str,
) -> dict[str, object]:
    """Build the JSON-serializable summary for one completed backtest."""
    if daily_records.empty:
        raise ValueError("daily_records cannot be empty")

    final_record = daily_records.iloc[-1]
    sell_trades = [trade for trade in state.trades if trade.action == TradeAction.SELL]
    t_sell_trades = [trade for trade in sell_trades if trade.lot_type in {LotType.T_ADD_1.value, LotType.T_ADD_2.value}]
    winning_t = [trade for trade in t_sell_trades if trade.realized_pnl > 0]
    open_t_lots = [lot for lot in state.open_lots if lot.lot_type != LotType.BASE]
    t_profits = [trade.realized_pnl for trade in t_sell_trades]
    total_realized = round_money(float(final_record["realized_pnl"]))
    final_floating = round_money(float(final_record["floating_pnl"]))
    total_pnl = round_money(total_realized + final_floating)
    max_capital_used = round_money(float(daily_records["max_capital_used"].max()))
    return_on_max_capital = 0.0 if max_capital_used <= 0 else round_rate(total_pnl / max_capital_used)

    return {
        "symbol": config.symbol,
        "entry_date": actual_entry_date,
        "end_date": actual_end_date,
        "base_price": round_money(state.base_price or 0.0),
        "final_target_price": round_money(state.final_target_price or 0.0),
        "total_realized_pnl": total_realized,
        "final_floating_pnl": final_floating,
        "total_pnl": total_pnl,
        "max_capital_used": max_capital_used,
        "return_on_max_capital": return_on_max_capital,
        "max_drawdown": round_rate(float(daily_records["drawdown"].min())),
        "trade_count": int(len([trade for trade in state.trades if trade.action != TradeAction.SKIP])),
        "win_rate_of_t_trades": 0.0 if not t_sell_trades else round_rate(len(winning_t) / len(t_sell_trades)),
        "average_t_profit": 0.0 if not t_profits else round_money(sum(t_profits) / len(t_profits)),
        "number_of_adds": int(state.total_add_count),
        "number_of_successful_t": int(state.successful_t_count),
        "number_of_failed_open_t_lots": int(len(open_t_lots)),
        "final_holding_shares": int(final_record["holding_shares"]),
        "final_market_value": round_money(float(final_record["market_value"])),
        "final_total_equity": round_money(float(final_record["total_equity"])),
    }
