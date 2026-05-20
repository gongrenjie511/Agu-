"""Configuration objects and shared money/share helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


LOT_SIZE = 100


def round_money(value: float) -> float:
    """Round money fields to two decimals for stable output."""
    return round(float(value), 2)


def round_rate(value: float) -> float:
    """Round ratio fields without losing small but meaningful returns."""
    return round(float(value), 4)


def floor_to_lot(shares: float, lot_size: int = LOT_SIZE) -> int:
    """Round shares down to an A-share board lot."""
    return int(shares // lot_size) * lot_size


def calc_buy_shares(amount: float, price: float, lot_size: int = LOT_SIZE) -> int:
    """Calculate buyable shares by amount, rounded down to board lots."""
    if amount <= 0:
        raise ValueError("amount must be positive")
    if price <= 0:
        raise ValueError("price must be positive")
    return floor_to_lot(amount / price, lot_size=lot_size)


@dataclass(frozen=True)
class BacktestConfig:
    """Runtime parameters for one symbol backtest."""

    symbol: str
    entry_date: str
    end_date: str
    initial_amount: float = 80000.0
    add1_amount: float = 50000.0
    add2_amount: float = 30000.0
    add1_drop: float = -0.05
    add2_drop: float = -0.07
    t_profit_rate: float = 0.04
    final_target_rate: float = 0.20
    max_capital: float = 160000.0
    stop_add_drop: float = -0.12
    max_add_times_per_day: int = 1
    max_total_add_times: Optional[int] = None
    buy_fee_rate: float = 0.0003
    sell_fee_rate: float = 0.0003
    stamp_tax_rate: float = 0.0005
    slippage_rate: float = 0.0005
    adjust: str = "qfq"
    force_stop_loss_rate: Optional[float] = None

    def validate(self) -> None:
        """Validate config values that would make the backtest invalid."""
        if not self.symbol:
            raise ValueError("symbol is required")
        if self.initial_amount <= 0:
            raise ValueError("initial_amount must be positive")
        if self.add1_amount <= 0 or self.add2_amount <= 0:
            raise ValueError("add amounts must be positive")
        if self.max_capital <= 0:
            raise ValueError("max_capital must be positive")
        if self.add1_drop >= 0 or self.add2_drop >= 0:
            raise ValueError("add drop rates must be negative")
        if self.add2_drop > self.add1_drop:
            raise ValueError("add2_drop should be deeper than add1_drop")
        if self.stop_add_drop >= 0:
            raise ValueError("stop_add_drop must be negative")
        if self.t_profit_rate <= 0 or self.final_target_rate <= 0:
            raise ValueError("profit rates must be positive")
        if self.max_add_times_per_day < 1:
            raise ValueError("max_add_times_per_day must be at least 1")
        if self.max_total_add_times is not None and self.max_total_add_times < 0:
            raise ValueError("max_total_add_times cannot be negative")
        if self.adjust not in {"qfq", "hfq", "none"}:
            raise ValueError("adjust must be one of: qfq, hfq, none")
