import pandas as pd
import pytest


flask = pytest.importorskip("flask")


def mock_data() -> pd.DataFrame:
    return pd.DataFrame(
        [
            ("2024-01-01", 100, 101, 99, 100),
            ("2024-01-02", 99, 98.8, 95, 98),
        ],
        columns=["date", "open", "high", "low", "close"],
    )


def form_payload() -> dict[str, str]:
    return {
        "data_source": "auto",
        "tushare_token": "",
        "symbol": "300750",
        "entry_date": "2024-01-01",
        "end_date": "2024-01-10",
        "initial_amount": "80000",
        "add1_amount": "50000",
        "add2_amount": "30000",
        "add1_drop": "-0.05",
        "add2_drop": "-0.07",
        "t_profit_rate": "0.04",
        "final_target_rate": "0.20",
        "max_capital": "160000",
        "stop_add_drop": "-0.12",
        "adjust": "qfq",
    }


def test_dashboard_home_opens() -> None:
    from web_app import create_app

    app = create_app()
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert "A 股底仓 + 正 T 策略看板" in response.get_data(as_text=True)
    assert "手动行情 CSV" not in response.get_data(as_text=True)
    assert "Tushare Token" in response.get_data(as_text=True)


def test_dashboard_post_runs_backtest(monkeypatch, tmp_path) -> None:
    import web_app

    monkeypatch.setattr(web_app, "load_a_share_daily", lambda **kwargs: mock_data())
    app = web_app.create_app()
    client = app.test_client()
    response = client.post("/", data=form_payload())
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "资金曲线" in html
    assert "收益率曲线" in html
    assert "持仓收益率" in html
    assert "交易明细" in html
    assert "Plotly.newPlot" in html


def test_dashboard_post_shows_data_error(monkeypatch, tmp_path) -> None:
    import web_app

    def raise_error(**kwargs):
        raise RuntimeError("mock data error")

    monkeypatch.setattr(web_app, "load_a_share_daily", raise_error)
    app = web_app.create_app()
    client = app.test_client()
    response = client.post("/", data=form_payload())
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "mock data error" in html
