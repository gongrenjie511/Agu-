"""Interactive HTML report generation with Plotly."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from jinja2 import Environment, FileSystemLoader, select_autoescape
from plotly.offline import get_plotlyjs


PROJECT_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = PROJECT_DIR / "templates"
STATIC_DIR = PROJECT_DIR / "static"


SUMMARY_LABELS = {
    "total_pnl": "总收益",
    "total_realized_pnl": "已实现收益",
    "final_floating_pnl": "最终浮动收益",
    "max_capital_used": "最大资金占用",
    "return_on_max_capital": "最大资金收益率",
    "max_drawdown": "最大回撤",
    "win_rate_of_t_trades": "T 交易胜率",
    "number_of_adds": "补仓次数",
    "number_of_successful_t": "成功 T 次数",
    "number_of_failed_open_t_lots": "未卖出 T 仓",
    "final_holding_shares": "最终持股数",
    "final_total_equity": "最终总权益",
}


def build_report_html(
    summary: dict[str, object],
    daily_records: pd.DataFrame,
    trades: pd.DataFrame,
    title: str,
) -> str:
    """Build a self-contained interactive HTML report."""
    if daily_records.empty:
        raise ValueError("daily_records cannot be empty")

    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("report.html")
    styles = _read_styles()
    visual_context = build_visual_context(summary=summary, daily_records=daily_records, trades=trades)
    return template.render(
        title=title,
        summary=summary,
        **visual_context,
        styles=styles,
    )


def write_report_html(
    output_path: str | Path,
    summary: dict[str, object],
    daily_records: pd.DataFrame,
    trades: pd.DataFrame,
    title: str,
) -> None:
    """Write an interactive HTML report to disk."""
    html = build_report_html(summary=summary, daily_records=daily_records, trades=trades, title=title)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def build_report_figures(daily_records: pd.DataFrame, trades: pd.DataFrame) -> dict[str, str]:
    """Create Plotly figures and return embeddable HTML fragments."""
    if daily_records.empty:
        raise ValueError("daily_records cannot be empty")
    return {
        "equity": _fig_to_html(_equity_figure(daily_records)),
        "returns": _fig_to_html(_returns_figure(daily_records)),
        "drawdown": _fig_to_html(_drawdown_figure(daily_records)),
        "price": _fig_to_html(_price_trade_figure(daily_records, trades)),
    }


def build_visual_context(
    summary: dict[str, object],
    daily_records: pd.DataFrame,
    trades: pd.DataFrame,
) -> dict[str, object]:
    """Build reusable context for static reports and the local web app."""
    return {
        "summary_items": _summary_items(summary),
        "chart_html": build_report_figures(daily_records=daily_records, trades=trades),
        "trades_table": _table_html(trades),
        "daily_table": _table_html(daily_records),
        "plotly_js": get_plotlyjs(),
    }


def _summary_items(summary: dict[str, object]) -> list[dict[str, Any]]:
    keys = [
        "total_pnl",
        "max_capital_used",
        "return_on_max_capital",
        "max_drawdown",
        "win_rate_of_t_trades",
        "number_of_adds",
        "number_of_successful_t",
        "final_holding_shares",
        "final_total_equity",
    ]
    return [{"key": key, "label": SUMMARY_LABELS.get(key, key), "value": _format_value(key, summary.get(key))} for key in keys]


def _format_value(key: str, value: object) -> str:
    if value is None:
        return "-"
    if key in {"return_on_max_capital", "max_drawdown", "win_rate_of_t_trades"}:
        return f"{float(value) * 100:.2f}%"
    if isinstance(value, (int, float)):
        if key in {"number_of_adds", "number_of_successful_t", "number_of_failed_open_t_lots", "final_holding_shares"}:
            return f"{int(value):,}"
        return f"{float(value):,.2f}"
    return str(value)


def _table_html(frame: pd.DataFrame) -> str:
    if frame.empty:
        return '<div class="empty-state">暂无数据</div>'
    return frame.to_html(index=False, classes="data-table", border=0, escape=True)


def _read_styles() -> str:
    path = STATIC_DIR / "styles.css"
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _fig_to_html(fig: go.Figure) -> str:
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=48, r=24, t=42, b=42),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(family="Arial, sans-serif", size=12),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displaylogo": False, "responsive": True})


def _equity_figure(daily_records: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily_records["date"],
            y=daily_records["total_equity"],
            mode="lines",
            name="总权益",
            line=dict(color="#1f77b4", width=2),
        )
    )
    fig.update_layout(title="资金曲线", yaxis_title="权益 / 收益")
    return fig


def _returns_figure(daily_records: pd.DataFrame) -> go.Figure:
    entry_capital = _first_positive(daily_records["capital_used"])
    frame = daily_records.copy()
    frame["entry_amount_return"] = 0.0
    if entry_capital > 0:
        frame["entry_amount_return"] = frame["total_equity"] / entry_capital
    frame["holding_return"] = frame.apply(
        lambda row: 0.0 if float(row["capital_used"]) <= 0 else float(row["floating_pnl"]) / float(row["capital_used"]),
        axis=1,
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["date"],
            y=frame["entry_amount_return"],
            mode="lines",
            name="相对建仓金额收益率",
            line=dict(color="#1f77b4", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=frame["date"],
            y=frame["holding_return"],
            mode="lines",
            name="持仓收益率",
            line=dict(color="#2e7d32", width=2),
        )
    )
    fig.update_layout(title="收益率曲线", yaxis_title="收益率")
    fig.update_yaxes(tickformat=".2%")
    return fig


def _drawdown_figure(daily_records: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily_records["date"],
            y=daily_records["drawdown"],
            mode="lines",
            name="回撤",
            fill="tozeroy",
            line=dict(color="#c0392b", width=2),
        )
    )
    fig.update_layout(title="回撤曲线", yaxis_title="回撤比例")
    fig.update_yaxes(tickformat=".2%")
    return fig


def _first_positive(series: pd.Series) -> float:
    positive = pd.to_numeric(series, errors="coerce")
    positive = positive[positive > 0]
    if positive.empty:
        return 0.0
    return float(positive.iloc[0])


def _price_trade_figure(daily_records: pd.DataFrame, trades: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily_records["date"],
            y=daily_records["close"],
            mode="lines",
            name="收盘价",
            line=dict(color="#34495e", width=2),
        )
    )
    if trades.empty:
        fig.update_layout(title="价格与交易点", yaxis_title="价格")
        return fig

    buy_trades = trades[trades["action"] == "BUY"]
    sell_trades = trades[trades["action"] == "SELL"]
    final_sells = sell_trades[sell_trades["reason"] == "final target take profit"]
    t_sells = sell_trades[sell_trades["reason"] != "final target take profit"]

    _add_trade_markers(fig, buy_trades, "买入 / 补仓", "#2e7d32", "triangle-up")
    _add_trade_markers(fig, t_sells, "T 卖出", "#f39c12", "triangle-down")
    _add_trade_markers(fig, final_sells, "最终清仓", "#c0392b", "x")
    fig.update_layout(title="价格走势与交易点", yaxis_title="价格")
    return fig


def _add_trade_markers(fig: go.Figure, trades: pd.DataFrame, name: str, color: str, symbol: str) -> None:
    if trades.empty:
        return
    hover_text = [
        f"{row.action} {row.lot_type}<br>价格: {row.price}<br>股数: {row.shares}<br>原因: {row.reason}"
        for row in trades.itertuples(index=False)
    ]
    fig.add_trace(
        go.Scatter(
            x=trades["date"],
            y=trades["price"],
            mode="markers",
            name=name,
            text=hover_text,
            hovertemplate="%{text}<extra></extra>",
            marker=dict(color=color, size=10, symbol=symbol, line=dict(width=1, color="#ffffff")),
        )
    )
