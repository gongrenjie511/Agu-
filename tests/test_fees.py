from config import BacktestConfig, calc_buy_shares
from strategy import calc_buy_cost, calc_sell_proceeds


def test_buy_shares_floor_to_100() -> None:
    assert calc_buy_shares(10000, 12.3) == 800
    assert calc_buy_shares(999, 10) == 0


def test_fee_and_tax_calculation() -> None:
    config = BacktestConfig(symbol="300750", entry_date="2024-01-01", end_date="2024-01-10")
    gross, fee, slippage, net_buy = calc_buy_cost(price=10, shares=1000, config=config)
    assert gross == 10000.0
    assert fee == 3.0
    assert slippage == 5.0
    assert net_buy == 10008.0

    gross, fee, tax, slippage, net_sell = calc_sell_proceeds(price=10, shares=1000, config=config)
    assert gross == 10000.0
    assert fee == 3.0
    assert tax == 5.0
    assert slippage == 5.0
    assert net_sell == 9987.0
