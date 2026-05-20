"""Command line entrypoint for the A-share T strategy backtester."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backtester import Backtester
from config import BacktestConfig
from data_loader import load_a_share_daily
from plot import plot_drawdown_curve, plot_equity_curve


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backtest A-share base + intraday add + positive-T strategy.")
    parser.add_argument("--symbol", required=True, help="6-digit A-share symbol, e.g. 300750")
    parser.add_argument("--entry-date", required=True, help="Entry date, YYYY-MM-DD")
    parser.add_argument("--end-date", required=True, help="End date, YYYY-MM-DD")
    parser.add_argument("--initial-amount", type=float, default=80000.0)
    parser.add_argument("--add1-amount", type=float, default=50000.0)
    parser.add_argument("--add2-amount", type=float, default=30000.0)
    parser.add_argument("--add1-drop", type=float, default=-0.05)
    parser.add_argument("--add2-drop", type=float, default=-0.07)
    parser.add_argument("--t-profit-rate", type=float, default=0.04)
    parser.add_argument("--final-target-rate", type=float, default=0.20)
    parser.add_argument("--max-capital", type=float, default=160000.0)
    parser.add_argument("--stop-add-drop", type=float, default=-0.12)
    parser.add_argument("--max-add-times-per-day", type=int, default=1)
    parser.add_argument("--max-total-add-times", type=int, default=None)
    parser.add_argument("--buy-fee-rate", type=float, default=0.0003)
    parser.add_argument("--sell-fee-rate", type=float, default=0.0003)
    parser.add_argument("--stamp-tax-rate", type=float, default=0.0005)
    parser.add_argument("--slippage-rate", type=float, default=0.0005)
    parser.add_argument("--adjust", choices=["qfq", "hfq", "none"], default="qfq")
    parser.add_argument("--data-source", choices=["auto", "tushare", "akshare"], default="auto")
    parser.add_argument("--tushare-token", default=None, help="Tushare Pro token, or set TUSHARE_TOKEN")
    parser.add_argument("--cache-dir", default="data_cache", help="Local market data cache directory")
    parser.add_argument("--no-cache", action="store_true", help="Disable local market data cache")
    parser.add_argument("--output-dir", default="outputs", help="Base output directory")
    parser.add_argument("--no-html-report", action="store_true", help="Do not generate report.html")
    return parser.parse_args()


def build_config(args: argparse.Namespace) -> BacktestConfig:
    return BacktestConfig(
        symbol=args.symbol,
        entry_date=args.entry_date,
        end_date=args.end_date,
        initial_amount=args.initial_amount,
        add1_amount=args.add1_amount,
        add2_amount=args.add2_amount,
        add1_drop=args.add1_drop,
        add2_drop=args.add2_drop,
        t_profit_rate=args.t_profit_rate,
        final_target_rate=args.final_target_rate,
        max_capital=args.max_capital,
        stop_add_drop=args.stop_add_drop,
        max_add_times_per_day=args.max_add_times_per_day,
        max_total_add_times=args.max_total_add_times,
        buy_fee_rate=args.buy_fee_rate,
        sell_fee_rate=args.sell_fee_rate,
        stamp_tax_rate=args.stamp_tax_rate,
        slippage_rate=args.slippage_rate,
        adjust=args.adjust,
    )


def main() -> None:
    args = parse_args()
    config = build_config(args)
    config.validate()

    data = load_a_share_daily(
        symbol=config.symbol,
        start_date=config.entry_date,
        end_date=config.end_date,
        adjust=config.adjust,
        data_source=args.data_source,
        tushare_token=args.tushare_token,
        cache_dir=args.cache_dir,
        use_cache=not args.no_cache,
    )
    result = Backtester(config=config, data=data).run()

    output_dir = write_backtest_outputs(
        config=config,
        result=result,
        output_base_dir=Path(args.output_dir),
        generate_html_report=not args.no_html_report,
    )

    print(f"Backtest finished. Outputs: {output_dir.resolve()}")
    print(json.dumps(result.summary, ensure_ascii=False, indent=2))


def write_backtest_outputs(
    config: BacktestConfig,
    result,
    output_base_dir: str | Path = "outputs",
    generate_html_report: bool = True,
) -> Path:
    """Persist CSV, JSON, PNG, and optional HTML report outputs."""
    output_dir = Path(output_base_dir) / f"{config.symbol}_{config.entry_date}_{config.end_date}"
    output_dir.mkdir(parents=True, exist_ok=True)
    result.trades.to_csv(output_dir / "trades.csv", index=False, encoding="utf-8-sig")
    result.daily_records.to_csv(output_dir / "daily_records.csv", index=False, encoding="utf-8-sig")
    with (output_dir / "summary.json").open("w", encoding="utf-8") as file:
        json.dump(result.summary, file, ensure_ascii=False, indent=2)
    plot_equity_curve(result.daily_records, output_dir / "equity_curve.png")
    plot_drawdown_curve(result.daily_records, output_dir / "drawdown_curve.png")
    if generate_html_report:
        from report import write_report_html

        title = f"{config.symbol} 回测报告"
        write_report_html(
            output_path=output_dir / "report.html",
            summary=result.summary,
            daily_records=result.daily_records,
            trades=result.trades,
            title=title,
        )
    return output_dir


if __name__ == "__main__":
    main()
