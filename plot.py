"""Plot helpers for backtest output."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_MPL_CACHE_DIR = Path(tempfile.gettempdir()) / "a_share_t_backtester_matplotlib"
_MPL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_MPL_CACHE_DIR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def plot_equity_curve(daily_records: pd.DataFrame, output_path: str | Path) -> None:
    """Save total equity curve as a PNG file."""
    _plot_line(
        daily_records=daily_records,
        y_col="total_equity",
        title="Equity Curve",
        ylabel="Equity / PnL",
        output_path=output_path,
    )


def plot_drawdown_curve(daily_records: pd.DataFrame, output_path: str | Path) -> None:
    """Save drawdown curve as a PNG file."""
    _plot_line(
        daily_records=daily_records,
        y_col="drawdown",
        title="Drawdown Curve",
        ylabel="Drawdown",
        output_path=output_path,
    )


def _plot_line(daily_records: pd.DataFrame, y_col: str, title: str, ylabel: str, output_path: str | Path) -> None:
    if daily_records.empty:
        raise ValueError("daily_records cannot be empty")
    dates = pd.to_datetime(daily_records["date"])
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(dates, daily_records[y_col], linewidth=1.8)
    ax.set_title(title)
    ax.set_xlabel("Date")
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
