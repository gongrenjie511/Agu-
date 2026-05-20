import pandas as pd
import pytest

from report import build_report_html


def sample_daily_records() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "date": "2024-01-01",
                "open": 100.0,
                "high": 101.0,
                "low": 99.0,
                "close": 100.0,
                "holding_shares": 800,
                "market_value": 80000.0,
                "total_cost": 80000.0,
                "floating_pnl": 0.0,
                "realized_pnl": 0.0,
                "total_equity": 0.0,
                "capital_used": 80000.0,
                "max_capital_used": 80000.0,
                "drawdown": 0.0,
                "note": "",
            },
            {
                "date": "2024-01-02",
                "open": 99.0,
                "high": 99.0,
                "low": 95.0,
                "close": 98.0,
                "holding_shares": 1300,
                "market_value": 127400.0,
                "total_cost": 127500.0,
                "floating_pnl": -100.0,
                "realized_pnl": 0.0,
                "total_equity": -100.0,
                "capital_used": 127500.0,
                "max_capital_used": 127500.0,
                "drawdown": 0.0,
                "note": "T_ADD_1 added",
            },
        ]
    )


def sample_trades() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "date": "2024-01-01",
                "action": "BUY",
                "symbol": "300750",
                "lot_id": "L0001",
                "lot_type": "BASE",
                "price": 100.0,
                "shares": 800,
                "gross_amount": 80000.0,
                "fee": 0.0,
                "tax": 0.0,
                "net_amount": 80000.0,
                "realized_pnl": 0.0,
                "reason": "initial base position",
            }
        ]
    )


def sample_summary() -> dict[str, object]:
    return {
        "symbol": "300750",
        "entry_date": "2024-01-01",
        "end_date": "2024-01-02",
        "total_pnl": -100.0,
        "total_realized_pnl": 0.0,
        "final_floating_pnl": -100.0,
        "max_capital_used": 127500.0,
        "return_on_max_capital": -0.0008,
        "max_drawdown": 0.0,
        "win_rate_of_t_trades": 0.0,
        "number_of_adds": 1,
        "number_of_successful_t": 0,
        "number_of_failed_open_t_lots": 1,
        "final_holding_shares": 1300,
        "final_total_equity": -100.0,
    }


def test_build_report_html_contains_metrics_charts_and_tables() -> None:
    html = build_report_html(
        summary=sample_summary(),
        daily_records=sample_daily_records(),
        trades=sample_trades(),
        title="测试报告",
    )
    assert "<!doctype html>" in html
    assert "测试报告" in html
    assert "总收益" in html
    assert "Plotly.newPlot" in html
    assert "收益率曲线" in html
    assert "相对建仓金额收益率" in html
    assert "交易明细" in html
    assert "daily_records" not in html
    assert "initial base position" in html


def test_build_report_html_allows_empty_trades() -> None:
    html = build_report_html(
        summary=sample_summary(),
        daily_records=sample_daily_records(),
        trades=pd.DataFrame(),
        title="空交易报告",
    )
    assert "暂无数据" in html


def test_build_report_html_rejects_empty_daily_records() -> None:
    with pytest.raises(ValueError, match="daily_records cannot be empty"):
        build_report_html(
            summary=sample_summary(),
            daily_records=pd.DataFrame(),
            trades=sample_trades(),
            title="错误报告",
        )
