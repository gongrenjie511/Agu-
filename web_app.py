"""Local Flask dashboard for running and visualizing backtests."""

from __future__ import annotations

import argparse
import os
from typing import Any

import pandas as pd

from backtester import Backtester
from config import BacktestConfig
from data_loader import load_a_share_daily
from report import build_visual_context


FIELDS = [
    {
        "name": "data_source",
        "label": "数据源",
        "type": "select",
        "options": ["auto", "tushare", "akshare"],
        "default": "auto",
    },
    {
        "name": "tushare_token",
        "label": "Tushare Token（可不填）",
        "type": "password",
        "step": "",
        "default": "",
        "required": False,
    },
    {"name": "symbol", "label": "股票代码", "type": "text", "step": "", "default": "300750"},
    {"name": "entry_date", "label": "建仓日期", "type": "date", "step": "", "default": "2024-02-01"},
    {"name": "end_date", "label": "结束日期", "type": "date", "step": "", "default": "2025-12-31"},
    {"name": "initial_amount", "label": "底仓金额", "type": "number", "step": "100", "default": "80000"},
    {"name": "add1_amount", "label": "第一档补仓金额", "type": "number", "step": "100", "default": "50000"},
    {"name": "add2_amount", "label": "第二档补仓金额", "type": "number", "step": "100", "default": "30000"},
    {"name": "add1_drop", "label": "第一档补仓跌幅", "type": "number", "step": "0.01", "default": "-0.05"},
    {"name": "add2_drop", "label": "第二档补仓跌幅", "type": "number", "step": "0.01", "default": "-0.07"},
    {"name": "t_profit_rate", "label": "T 仓止盈率", "type": "number", "step": "0.01", "default": "0.04"},
    {"name": "final_target_rate", "label": "最终目标收益率", "type": "number", "step": "0.01", "default": "0.20"},
    {"name": "max_capital", "label": "最大资金占用", "type": "number", "step": "100", "default": "160000"},
    {"name": "stop_add_drop", "label": "停止补仓跌幅", "type": "number", "step": "0.01", "default": "-0.12"},
    {"name": "adjust", "label": "复权方式", "type": "select", "options": ["qfq", "hfq", "none"], "default": "qfq"},
]


def create_app():
    """Create the local Flask app."""
    from flask import Flask, render_template, request

    app = Flask(__name__)

    @app.route("/", methods=["GET", "POST"])
    def dashboard():
        form = _default_form()
        error = None
        context: dict[str, Any] = {
            "fields": FIELDS,
            "form": form,
            "summary": None,
            "summary_items": [],
            "chart_html": {},
            "trades_table": "",
            "daily_table": "",
            "plotly_js": None,
            "error": None,
        }
        if request.method == "POST":
            form.update({field["name"]: request.form.get(field["name"], form[field["name"]]) for field in FIELDS})
            try:
                config = _config_from_form(form)
                data = _load_market_data(form=form, config=config)
                try:
                    result = Backtester(config=config, data=data).run()
                except ValueError as exc:
                    if "no market data in requested date range" in str(exc):
                        raise ValueError(_date_range_error(data, config)) from exc
                    raise
                context.update(build_visual_context(result.summary, result.daily_records, result.trades))
                context["summary"] = result.summary
            except Exception as exc:
                error = str(exc)
        context["form"] = form
        context["error"] = error
        return render_template("dashboard.html", **context)

    return app


def _default_form() -> dict[str, str]:
    return {field["name"]: str(field["default"]) for field in FIELDS}


def _load_market_data(form: dict[str, str], config: BacktestConfig) -> pd.DataFrame:
    try:
        return load_a_share_daily(
            symbol=config.symbol,
            start_date=config.entry_date,
            end_date=config.end_date,
            adjust=config.adjust,
            data_source=form["data_source"],
            tushare_token=form["tushare_token"],
            cache_dir="data_cache",
            use_cache=True,
        )
    except Exception as exc:
        raise RuntimeError(
            "行情拉取失败。建议使用 Auto 并填写 Tushare Token；成功拉取后会写入本地缓存，后续优先读缓存。"
            f" 原始错误：{exc}"
        ) from exc


def _date_range_error(data: pd.DataFrame, config: BacktestConfig) -> str:
    dates = pd.to_datetime(data["date"], errors="coerce").dropna()
    if dates.empty:
        return "当前行情数据没有有效日期，请检查 date 字段。"
    start = dates.min().strftime("%Y-%m-%d")
    end = dates.max().strftime("%Y-%m-%d")
    return (
        f"当前数据源/缓存对 {config.symbol} 返回的行情数据范围是 {start} 到 {end}，"
        f"但你选择的回测区间是 {config.entry_date} 到 {config.end_date}。"
        "请把建仓日期/结束日期改到该股票可用行情范围内。"
    )


def _config_from_form(form: dict[str, str]) -> BacktestConfig:
    config = BacktestConfig(
        symbol=form["symbol"].strip(),
        entry_date=form["entry_date"],
        end_date=form["end_date"],
        initial_amount=float(form["initial_amount"]),
        add1_amount=float(form["add1_amount"]),
        add2_amount=float(form["add2_amount"]),
        add1_drop=float(form["add1_drop"]),
        add2_drop=float(form["add2_drop"]),
        t_profit_rate=float(form["t_profit_rate"]),
        final_target_rate=float(form["final_target_rate"]),
        max_capital=float(form["max_capital"]),
        stop_add_drop=float(form["stop_add_drop"]),
        adjust=form["adjust"],
    )
    config.validate()
    return config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the local A-share backtest dashboard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    return parser.parse_args()


app = create_app()


def main() -> None:
    args = parse_args()
    port = int(os.getenv("PORT", args.port))
    app.run(host=args.host, port=port, debug=False)


if __name__ == "__main__":
    main()
