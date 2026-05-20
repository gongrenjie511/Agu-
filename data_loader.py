"""Daily A-share data loaders with cache, Tushare, and AKShare fallback."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd


class DataLoaderError(RuntimeError):
    """Raised when market data cannot be loaded or normalized."""


def load_a_share_daily(
    symbol: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    data_source: str = "auto",
    tushare_token: str | None = None,
    cache_dir: str | Path = "data_cache",
    use_cache: bool = True,
) -> pd.DataFrame:
    """Load daily bars with cache-first multi-source fallback.

    data_source:
        auto: cache -> Tushare when token is available -> AKShare
        tushare: cache -> Tushare only
        akshare: cache -> AKShare only
    """
    _validate_inputs(symbol=symbol, start_date=start_date, end_date=end_date, adjust=adjust, data_source=data_source)
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    cache_path = _cache_path(cache_dir=cache_dir, symbol=symbol, adjust=adjust)

    errors: list[str] = []
    if use_cache:
        cached = _read_cache(cache_path)
        if cached is not None and _covers_range(cached, start, end):
            return _filter_range(cached, start, end)

    sources = _source_order(data_source=data_source, tushare_token=tushare_token)
    for source in sources:
        try:
            if source == "tushare":
                frame = load_a_share_daily_tushare(symbol, start_date, end_date, adjust, tushare_token)
            elif source == "akshare":
                frame = load_a_share_daily_akshare(symbol, start_date, end_date, adjust)
            else:
                raise DataLoaderError(f"unsupported data source: {source}")
            if use_cache:
                frame = _merge_and_write_cache(cache_path=cache_path, cached=_read_cache(cache_path), incoming=frame)
            return _filter_range(frame, start, end)
        except Exception as exc:
            errors.append(f"{source}: {exc}")

    cached = _read_cache(cache_path) if use_cache else None
    if cached is not None and not cached.empty:
        available = _available_range(cached)
        raise DataLoaderError(
            f"所有远程数据源均失败，且本地缓存不覆盖请求区间。缓存范围：{available}。错误："
            + " | ".join(errors)
        )
    raise DataLoaderError("所有数据源均拉取失败：" + " | ".join(errors))


def load_a_share_daily_akshare(symbol: str, start_date: str, end_date: str, adjust: str = "qfq") -> pd.DataFrame:
    """Load A-share daily bars from AKShare and normalize column names."""
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    try:
        import akshare as ak
    except ImportError as exc:
        raise DataLoaderError("akshare is not installed; run: pip install -r requirements.txt") from exc

    try:
        raw = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=start.strftime("%Y%m%d"),
            end_date=end.strftime("%Y%m%d"),
            adjust=_normalize_akshare_adjust(adjust),
        )
    except Exception as exc:
        raise DataLoaderError(f"AKShare failed to load data for {symbol}: {exc}") from exc

    if raw is None or raw.empty:
        raise DataLoaderError(f"AKShare returned no data for {symbol} in requested range")

    frame = raw.rename(
        columns={
            "日期": "date",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
        }
    )
    return _normalize_frame(frame, source="AKShare")


def load_a_share_daily_tushare(
    symbol: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    tushare_token: str | None = None,
) -> pd.DataFrame:
    """Load A-share daily bars from Tushare Pro."""
    token = (tushare_token or os.getenv("TUSHARE_TOKEN") or "").strip()
    if not token:
        raise DataLoaderError("Tushare token is missing; set TUSHARE_TOKEN or fill token in the web form")
    try:
        import tushare as ts
    except ImportError as exc:
        raise DataLoaderError("tushare is not installed; run: pip install -r requirements.txt") from exc

    ts.set_token(token)
    ts_code = _to_tushare_code(symbol)
    start = pd.to_datetime(start_date).strftime("%Y%m%d")
    end = pd.to_datetime(end_date).strftime("%Y%m%d")
    adj = None if adjust == "none" else adjust
    try:
        raw = ts.pro_bar(ts_code=ts_code, start_date=start, end_date=end, adj=adj, freq="D")
    except Exception as exc:
        raise DataLoaderError(f"Tushare failed to load data for {ts_code}: {exc}") from exc
    if raw is None or raw.empty:
        raise DataLoaderError(f"Tushare returned no data for {ts_code} in requested range")
    frame = raw.rename(columns={"trade_date": "date", "vol": "volume"})
    return _normalize_frame(frame, source="Tushare")


def _validate_inputs(symbol: str, start_date: str, end_date: str, adjust: str, data_source: str) -> None:
    if not re.fullmatch(r"\d{6}", symbol):
        raise ValueError("A-share symbol must be a 6-digit code, e.g. 300750")
    if pd.to_datetime(start_date) > pd.to_datetime(end_date):
        raise ValueError("start_date cannot be later than end_date")
    if adjust not in {"qfq", "hfq", "none"}:
        raise ValueError("adjust must be one of: qfq, hfq, none")
    if data_source not in {"auto", "tushare", "akshare"}:
        raise ValueError("data_source must be one of: auto, tushare, akshare")


def _source_order(data_source: str, tushare_token: str | None) -> list[str]:
    if data_source == "tushare":
        return ["tushare"]
    if data_source == "akshare":
        return ["akshare"]
    return ["tushare", "akshare"] if (tushare_token or os.getenv("TUSHARE_TOKEN")) else ["akshare"]


def _normalize_akshare_adjust(adjust: str) -> str:
    return "" if adjust == "none" else adjust


def _normalize_frame(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    required = ["date", "open", "high", "low", "close"]
    missing = [col for col in required if col not in frame.columns]
    if missing:
        raise DataLoaderError(f"{source} response missing columns: {missing}")
    columns = required + (["volume"] if "volume" in frame.columns else [])
    out = frame[columns].copy()
    out["date"] = pd.to_datetime(out["date"].astype(str), errors="coerce")
    for col in ("open", "high", "low", "close"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "volume" in out.columns:
        out["volume"] = pd.to_numeric(out["volume"], errors="coerce").fillna(0)
    out = out.dropna(subset=["date", "open", "high", "low", "close"])
    if out.empty:
        raise DataLoaderError(f"{source} data became empty after normalization")
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    return out.sort_values("date").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)


def _to_tushare_code(symbol: str) -> str:
    if symbol.startswith(("6", "9")):
        return f"{symbol}.SH"
    if symbol.startswith(("0", "2", "3")):
        return f"{symbol}.SZ"
    if symbol.startswith(("4", "8")):
        return f"{symbol}.BJ"
    raise ValueError(f"cannot infer exchange for symbol: {symbol}")


def _cache_path(cache_dir: str | Path, symbol: str, adjust: str) -> Path:
    return Path(cache_dir) / f"{symbol}_{adjust}_daily.csv"


def _read_cache(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return _normalize_frame(pd.read_csv(path), source="cache")
    except Exception:
        return None


def _merge_and_write_cache(cache_path: Path, cached: pd.DataFrame | None, incoming: pd.DataFrame) -> pd.DataFrame:
    frame = incoming if cached is None else pd.concat([cached, incoming], ignore_index=True)
    frame = _normalize_frame(frame, source="cache")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(cache_path, index=False, encoding="utf-8")
    return frame


def _covers_range(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> bool:
    dates = pd.to_datetime(frame["date"], errors="coerce").dropna()
    return not dates.empty and dates.min() <= start and dates.max() >= end


def _filter_range(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    out = frame.copy()
    dates = pd.to_datetime(out["date"], errors="coerce")
    out = out[(dates >= start) & (dates <= end)].copy()
    if out.empty:
        raise DataLoaderError(f"no market data in requested date range; available cache/source range: {_available_range(frame)}")
    return out.sort_values("date").reset_index(drop=True)


def _available_range(frame: pd.DataFrame) -> str:
    dates = pd.to_datetime(frame["date"], errors="coerce").dropna()
    if dates.empty:
        return "unknown"
    return f"{dates.min().strftime('%Y-%m-%d')} to {dates.max().strftime('%Y-%m-%d')}"
