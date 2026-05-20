"""Strategy data structures and execution primitives."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Optional

from config import BacktestConfig, calc_buy_shares, round_money, round_rate


class LotType(str, Enum):
    BASE = "BASE"
    T_ADD_1 = "T_ADD_1"
    T_ADD_2 = "T_ADD_2"


class TradeAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    SKIP = "SKIP"


@dataclass
class Lot:
    """A single buy lot."""

    lot_id: str
    buy_date: str
    buy_price: float
    shares: int
    cost: float
    lot_type: LotType
    target_sell_price: Optional[float]
    is_open: bool = True
    sell_date: Optional[str] = None
    sell_price: Optional[float] = None
    realized_pnl: float = 0.0


@dataclass
class Trade:
    """One trade or skipped order event."""

    date: str
    action: TradeAction
    symbol: str
    lot_id: str
    lot_type: str
    price: float
    shares: int
    gross_amount: float
    fee: float
    tax: float
    net_amount: float
    realized_pnl: float
    reason: str

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["action"] = self.action.value
        for key in ("price", "gross_amount", "fee", "tax", "net_amount", "realized_pnl"):
            data[key] = round_money(float(data[key]))
        return data


@dataclass
class DailyRecord:
    """End-of-day portfolio state."""

    date: str
    open: float
    high: float
    low: float
    close: float
    holding_shares: int
    market_value: float
    total_cost: float
    floating_pnl: float
    realized_pnl: float
    total_equity: float
    capital_used: float
    max_capital_used: float
    drawdown: float
    note: str = ""

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        money_keys = {
            "open",
            "high",
            "low",
            "close",
            "market_value",
            "total_cost",
            "floating_pnl",
            "realized_pnl",
            "total_equity",
            "capital_used",
            "max_capital_used",
        }
        for key in money_keys:
            data[key] = round_money(float(data[key]))
        data["drawdown"] = round_rate(float(data["drawdown"]))
        return data


def calc_buy_cost(price: float, shares: int, config: BacktestConfig) -> tuple[float, float, float, float]:
    """Return gross amount, brokerage fee, slippage cost, and cash outflow."""
    gross = price * shares
    fee = gross * config.buy_fee_rate
    slippage = gross * config.slippage_rate
    net_amount = gross + fee + slippage
    return round_money(gross), round_money(fee), round_money(slippage), round_money(net_amount)


def calc_sell_proceeds(price: float, shares: int, config: BacktestConfig) -> tuple[float, float, float, float, float]:
    """Return gross amount, brokerage fee, stamp tax, slippage cost, and cash inflow."""
    gross = price * shares
    fee = gross * config.sell_fee_rate
    tax = gross * config.stamp_tax_rate
    slippage = gross * config.slippage_rate
    net_amount = gross - fee - tax - slippage
    return round_money(gross), round_money(fee), round_money(tax), round_money(slippage), round_money(net_amount)


class StrategyState:
    """Mutable strategy state for one symbol."""

    def __init__(self, config: BacktestConfig) -> None:
        self.config = config
        self.base_price: Optional[float] = None
        self.final_target_price: Optional[float] = None
        self.lots: list[Lot] = []
        self.trades: list[Trade] = []
        self.realized_pnl: float = 0.0
        self.max_capital_used: float = 0.0
        self.total_add_count: int = 0
        self.successful_t_count: int = 0
        self._lot_seq: int = 0

    @property
    def open_lots(self) -> list[Lot]:
        return [lot for lot in self.lots if lot.is_open]

    @property
    def holding_shares(self) -> int:
        return sum(lot.shares for lot in self.open_lots)

    @property
    def capital_used(self) -> float:
        return round_money(sum(lot.cost for lot in self.open_lots))

    def next_lot_id(self) -> str:
        self._lot_seq += 1
        return f"L{self._lot_seq:04d}"

    def can_add(self, prospective_cost: float, price_for_stop: float) -> bool:
        """Check total add limits, stop-add threshold, and max capital."""
        if self.base_price is None:
            return False
        stop_add_price = self.base_price * (1 + self.config.stop_add_drop)
        if price_for_stop < stop_add_price:
            return False
        if self.config.max_total_add_times is not None and self.total_add_count >= self.config.max_total_add_times:
            return False
        return self.capital_used + prospective_cost <= self.config.max_capital

    def buy_lot(self, date: str, lot_type: LotType, price: float, amount: float, reason: str) -> Optional[Lot]:
        """Buy a lot by configured amount and record the trade."""
        shares = calc_buy_shares(amount, price)
        lot_id = self.next_lot_id()
        if shares <= 0:
            self.trades.append(
                Trade(
                    date=date,
                    action=TradeAction.SKIP,
                    symbol=self.config.symbol,
                    lot_id=lot_id,
                    lot_type=lot_type.value,
                    price=price,
                    shares=0,
                    gross_amount=0.0,
                    fee=0.0,
                    tax=0.0,
                    net_amount=0.0,
                    realized_pnl=0.0,
                    reason=f"{reason}: amount cannot buy one board lot",
                )
            )
            return None

        gross, fee, _slippage, net_amount = calc_buy_cost(price, shares, self.config)
        target = None
        if lot_type != LotType.BASE:
            target = round_money(price * (1 + self.config.t_profit_rate))
        lot = Lot(
            lot_id=lot_id,
            buy_date=date,
            buy_price=round_money(price),
            shares=shares,
            cost=net_amount,
            lot_type=lot_type,
            target_sell_price=target,
        )
        self.lots.append(lot)
        if lot_type != LotType.BASE:
            self.total_add_count += 1
        self.max_capital_used = max(self.max_capital_used, self.capital_used)
        self.trades.append(
            Trade(
                date=date,
                action=TradeAction.BUY,
                symbol=self.config.symbol,
                lot_id=lot_id,
                lot_type=lot_type.value,
                price=round_money(price),
                shares=shares,
                gross_amount=gross,
                fee=fee,
                tax=0.0,
                net_amount=net_amount,
                realized_pnl=0.0,
                reason=reason,
            )
        )
        return lot

    def sell_lot(self, date: str, lot: Lot, price: float, reason: str) -> Trade:
        """Sell an open lot fully and record realized PnL."""
        gross, fee, tax, _slippage, net_amount = calc_sell_proceeds(price, lot.shares, self.config)
        realized_pnl = round_money(net_amount - lot.cost)
        lot.is_open = False
        lot.sell_date = date
        lot.sell_price = round_money(price)
        lot.realized_pnl = realized_pnl
        self.realized_pnl = round_money(self.realized_pnl + realized_pnl)
        if lot.lot_type != LotType.BASE and realized_pnl > 0:
            self.successful_t_count += 1
        trade = Trade(
            date=date,
            action=TradeAction.SELL,
            symbol=self.config.symbol,
            lot_id=lot.lot_id,
            lot_type=lot.lot_type.value,
            price=round_money(price),
            shares=lot.shares,
            gross_amount=gross,
            fee=fee,
            tax=tax,
            net_amount=net_amount,
            realized_pnl=realized_pnl,
            reason=reason,
        )
        self.trades.append(trade)
        return trade
