"""Backtest engine for the base-position plus positive-T strategy."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from config import BacktestConfig, round_money, round_rate
from metrics import build_summary
from strategy import DailyRecord, LotType, StrategyState, calc_buy_cost, calc_buy_shares


REQUIRED_COLUMNS = {"date", "open", "high", "low", "close"}


@dataclass
class BacktestResult:
    """Backtest output collections."""

    trades: pd.DataFrame
    daily_records: pd.DataFrame
    summary: dict[str, object]


class Backtester:
    """Run a single-symbol daily-line backtest."""

    def __init__(self, config: BacktestConfig, data: pd.DataFrame) -> None:
        config.validate()
        missing = REQUIRED_COLUMNS.difference(data.columns)
        if missing:
            raise ValueError(f"data missing required columns: {sorted(missing)}")
        self.config = config
        self.data = self._prepare_data(data)
        self.state = StrategyState(config)
        self.daily_records: list[DailyRecord] = []
        self._peak_equity: float = 0.0

    def _prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        frame = data.copy()
        frame["date"] = pd.to_datetime(frame["date"])
        for col in ("open", "high", "low", "close"):
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame = frame.dropna(subset=["date", "open", "high", "low", "close"])
        frame = frame.sort_values("date").reset_index(drop=True)
        start = pd.to_datetime(self.config.entry_date)
        end = pd.to_datetime(self.config.end_date)
        frame = frame[(frame["date"] >= start) & (frame["date"] <= end)].copy()
        if frame.empty:
            raise ValueError("no market data in requested date range")
        frame["date"] = frame["date"].dt.strftime("%Y-%m-%d")
        return frame.reset_index(drop=True)

    def run(self) -> BacktestResult:
        """Execute the full backtest and return tabular outputs plus summary."""
        entry_row = self.data.iloc[0]
        entry_date = str(entry_row["date"])
        self.state.base_price = round_money(float(entry_row["open"]))
        self.state.final_target_price = round_money(self.state.base_price * (1 + self.config.final_target_rate))
        self.state.buy_lot(
            date=entry_date,
            lot_type=LotType.BASE,
            price=self.state.base_price,
            amount=self.config.initial_amount,
            reason="initial base position",
        )

        for row in self.data.itertuples(index=False):
            note_parts: list[str] = []
            date = str(row.date)
            open_price = float(row.open)
            high = float(row.high)
            low = float(row.low)
            close = float(row.close)

            if self.state.final_target_price is None or self.state.base_price is None:
                raise RuntimeError("strategy state is not initialized")

            # Daily-bar assumption: if the final target is touched, clear all open lots
            # at the target price and do not add new T lots on the same day.
            if self.state.holding_shares > 0 and high >= self.state.final_target_price:
                for lot in list(self.state.open_lots):
                    self.state.sell_lot(date, lot, self.state.final_target_price, "final target take profit")
                note_parts.append("final target triggered")
                self._record_daily(date, open_price, high, low, close, "; ".join(note_parts))
                break

            daily_add_counts: dict[LotType, int] = {LotType.T_ADD_1: 0, LotType.T_ADD_2: 0}
            self._try_add_lot(
                date=date,
                low=low,
                lot_type=LotType.T_ADD_1,
                trigger_price=round_money(self.state.base_price * (1 + self.config.add1_drop)),
                amount=self.config.add1_amount,
                daily_add_counts=daily_add_counts,
                note_parts=note_parts,
            )
            self._try_add_lot(
                date=date,
                low=low,
                lot_type=LotType.T_ADD_2,
                trigger_price=round_money(self.state.base_price * (1 + self.config.add2_drop)),
                amount=self.config.add2_amount,
                daily_add_counts=daily_add_counts,
                note_parts=note_parts,
            )

            for lot in list(self.state.open_lots):
                if lot.lot_type == LotType.BASE or lot.target_sell_price is None:
                    continue
                if high >= lot.target_sell_price:
                    self.state.sell_lot(date, lot, lot.target_sell_price, "T lot target sell")
                    note_parts.append(f"{lot.lot_type.value} sold")

            self._record_daily(date, open_price, high, low, close, "; ".join(note_parts))

        trades_df = pd.DataFrame([trade.to_dict() for trade in self.state.trades])
        daily_df = pd.DataFrame([record.to_dict() for record in self.daily_records])
        summary = build_summary(
            config=self.config,
            state=self.state,
            daily_records=daily_df,
            actual_entry_date=str(self.data.iloc[0]["date"]),
            actual_end_date=str(self.daily_records[-1].date) if self.daily_records else self.config.end_date,
        )
        return BacktestResult(trades=trades_df, daily_records=daily_df, summary=summary)

    def _try_add_lot(
        self,
        date: str,
        low: float,
        lot_type: LotType,
        trigger_price: float,
        amount: float,
        daily_add_counts: dict[LotType, int],
        note_parts: list[str],
    ) -> None:
        if low > trigger_price:
            return
        if daily_add_counts[lot_type] >= self.config.max_add_times_per_day:
            return
        shares = calc_buy_shares(amount, trigger_price)
        if shares <= 0:
            self.state.buy_lot(date, lot_type, trigger_price, amount, f"{lot_type.value} skipped")
            return
        _gross, _fee, _slippage, prospective_cost = calc_buy_cost(trigger_price, shares, self.config)
        if not self.state.can_add(prospective_cost=prospective_cost, price_for_stop=low):
            note_parts.append(f"{lot_type.value} blocked by risk control")
            return
        self.state.buy_lot(date, lot_type, trigger_price, amount, f"{lot_type.value} trigger")
        daily_add_counts[lot_type] += 1
        note_parts.append(f"{lot_type.value} added")

    def _record_daily(self, date: str, open_price: float, high: float, low: float, close: float, note: str) -> None:
        holding_shares = self.state.holding_shares
        market_value = round_money(holding_shares * close)
        total_cost = self.state.capital_used
        floating_pnl = round_money(market_value - total_cost)
        total_equity = round_money(self.state.realized_pnl + floating_pnl)
        self._peak_equity = max(self._peak_equity, total_equity)
        drawdown = 0.0 if self._peak_equity <= 0 else round_rate((total_equity - self._peak_equity) / self._peak_equity)
        self.daily_records.append(
            DailyRecord(
                date=date,
                open=round_money(open_price),
                high=round_money(high),
                low=round_money(low),
                close=round_money(close),
                holding_shares=holding_shares,
                market_value=market_value,
                total_cost=total_cost,
                floating_pnl=floating_pnl,
                realized_pnl=round_money(self.state.realized_pnl),
                total_equity=total_equity,
                capital_used=total_cost,
                max_capital_used=round_money(self.state.max_capital_used),
                drawdown=drawdown,
                note=note,
            )
        )
