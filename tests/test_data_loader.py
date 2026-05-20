import pandas as pd

from data_loader import load_a_share_daily


def mock_data(start: str = "2024-01-01", end: str = "2024-01-03") -> pd.DataFrame:
    return pd.DataFrame(
        [
            (start, 10, 11, 9, 10),
            ("2024-01-02", 10, 12, 9, 11),
            (end, 11, 12, 10, 11),
        ],
        columns=["date", "open", "high", "low", "close"],
    )


def test_load_uses_cache_when_range_is_covered(tmp_path, monkeypatch) -> None:
    cache_file = tmp_path / "300750_qfq_daily.csv"
    mock_data().to_csv(cache_file, index=False)

    def fail_remote(*args, **kwargs):
        raise AssertionError("remote source should not be called")

    monkeypatch.setattr("data_loader.load_a_share_daily_tushare", fail_remote)
    monkeypatch.setattr("data_loader.load_a_share_daily_akshare", fail_remote)

    data = load_a_share_daily(
        symbol="300750",
        start_date="2024-01-01",
        end_date="2024-01-03",
        adjust="qfq",
        data_source="auto",
        cache_dir=tmp_path,
    )
    assert len(data) == 3


def test_auto_falls_back_from_tushare_to_akshare(tmp_path, monkeypatch) -> None:
    def fail_tushare(*args, **kwargs):
        raise RuntimeError("tushare down")

    def ok_akshare(*args, **kwargs):
        return mock_data()

    monkeypatch.setenv("TUSHARE_TOKEN", "token")
    monkeypatch.setattr("data_loader.load_a_share_daily_tushare", fail_tushare)
    monkeypatch.setattr("data_loader.load_a_share_daily_akshare", ok_akshare)

    data = load_a_share_daily(
        symbol="300750",
        start_date="2024-01-01",
        end_date="2024-01-03",
        adjust="qfq",
        data_source="auto",
        cache_dir=tmp_path,
    )
    assert len(data) == 3
    assert (tmp_path / "300750_qfq_daily.csv").exists()
