# A 股底仓 + 日内补仓 + 正 T 回测项目

本项目用于在本地回测“底仓 + 日内补仓 + 正 T 卖出 + 趋势目标止盈”的 A 股交易策略。项目只处理历史行情和回测结果，不包含任何实盘交易接口。

**免责声明：本项目仅用于研究和回测，不构成投资建议。历史回测不代表未来收益。**

## 项目结构

```text
a_share_t_backtester/
  requirements.txt
  README.md
  main.py
  config.py
  data_loader.py
  strategy.py
  backtester.py
  metrics.py
  plot.py
  report.py
  web_app.py
  templates/
    dashboard.html
    report.html
  static/
    styles.css
  tests/
    test_strategy.py
    test_fees.py
    test_report.py
    test_web_app.py
```

## 安装

建议使用 Python 3.10+。

```bash
cd /Users/gong/Desktop/第一期说明书/a_share_t_backtester
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 运行

默认使用 `auto` 数据源拉取 A 股日线行情，默认前复权。`auto` 会先读本地缓存，再尝试 Tushare，最后尝试 AKShare。

```bash
python main.py --symbol 300750 --entry-date 2024-02-01 --end-date 2025-12-31
```

如需启用 Tushare，先设置 token：

```bash
export TUSHARE_TOKEN="你的Tushare Token"
python main.py --symbol 300750 --entry-date 2024-02-01 --end-date 2025-12-31 --data-source auto
```

命令行回测默认会额外生成一个交互式网页报告 `report.html`。如果只想生成 CSV、JSON 和 PNG，可以加：

```bash
python main.py --symbol 300750 --entry-date 2024-02-01 --end-date 2025-12-31 --no-html-report
```

带完整参数示例：

```bash
python main.py \
  --symbol 300750 \
  --entry-date 2024-02-01 \
  --end-date 2025-12-31 \
  --initial-amount 80000 \
  --add1-amount 50000 \
  --add2-amount 30000 \
  --add1-drop -0.05 \
  --add2-drop -0.07 \
  --t-profit-rate 0.04 \
  --final-target-rate 0.20 \
  --max-capital 160000 \
  --stop-add-drop -0.12 \
  --adjust qfq
```

## 参数说明

- `--symbol`：6 位 A 股代码，例如 `300750`。
- `--entry-date`：建仓日期，格式 `YYYY-MM-DD`。如果当天不是交易日，会使用日期区间内第一条行情。
- `--end-date`：回测结束日期。
- `--initial-amount`：底仓买入金额，默认 `80000`。
- `--add1-amount`：第一档补仓金额，默认 `50000`。
- `--add2-amount`：第二档补仓金额，默认 `30000`。
- `--add1-drop`：第一档补仓触发跌幅，默认 `-0.05`。
- `--add2-drop`：第二档补仓触发跌幅，默认 `-0.07`。
- `--t-profit-rate`：T 仓目标盈利率，默认 `0.04`。
- `--final-target-rate`：总止盈目标，默认 `0.20`。
- `--max-capital`：最大资金占用，默认 `160000`。
- `--stop-add-drop`：停止继续补仓阈值，默认 `-0.12`。
- `--max-add-times-per-day`：每天每个补仓档位最多触发次数，默认 `1`。
- `--max-total-add-times`：总补仓次数上限，默认不限制。
- `--buy-fee-rate`：买入手续费率，默认 `0.0003`。
- `--sell-fee-rate`：卖出手续费率，默认 `0.0003`。
- `--stamp-tax-rate`：印花税率，默认 `0.0005`。
- `--slippage-rate`：滑点成本率，默认 `0.0005`。
- `--adjust`：复权方式，支持 `qfq`、`hfq`、`none`。
- `--data-source`：数据源，支持 `auto`、`tushare`、`akshare`，默认 `auto`。
- `--tushare-token`：Tushare Pro token，也可用环境变量 `TUSHARE_TOKEN`。
- `--cache-dir`：本地行情缓存目录，默认 `data_cache`。
- `--no-cache`：禁用本地行情缓存。
- `--no-html-report`：不生成交互式 HTML 报告。

## 本地网页看板

安装依赖后可以启动 Flask 本地 Web App：

```bash
python web_app.py --host 127.0.0.1 --port 5000
```

然后在浏览器打开：

```text
http://127.0.0.1:5000
```

网页可以填写数据源、Tushare Token、股票代码、建仓日期、结束日期、补仓参数、T 仓止盈率、最终目标收益率、最大资金占用、停止补仓阈值和复权方式。提交后会调用同一套回测核心逻辑，并在当前页面直接展示核心指标、交互式资金曲线、收益率曲线、回撤曲线、价格与交易点、交易明细和每日持仓。

Web App 默认不写出 `outputs/` 文件，适合现场调参数和直接看结果。需要保存 CSV、JSON、PNG 和静态 `report.html` 时，使用 `main.py` 命令行回测。

数据源说明：

- `auto`：先读本地缓存；缓存不覆盖区间时，优先用 Tushare；Tushare 不可用时再用 AKShare。
- `tushare`：只用 Tushare，需要 token。
- `akshare`：只用 AKShare，不需要 token，但稳定性取决于东方财富接口和本机网络。

成功拉取的行情会缓存到 `data_cache/`。后续同一股票、同一复权方式、同一日期范围如果缓存已覆盖，会直接读本地文件，减少远程接口断开风险。

## 策略说明

1. 建仓日使用开盘价买入底仓。
2. 记录第一次建仓价格 `base_price`。
3. 最终目标价为 `base_price * (1 + final_target_rate)`。
4. 第一档补仓价为 `base_price * (1 + add1_drop)`。
5. 第二档补仓价为 `base_price * (1 + add2_drop)`。
6. 每一笔买入都作为独立 lot 记录。
7. `BASE` 底仓不参与 T 卖出，只在最终目标价触发时清仓。
8. `T_ADD_1`、`T_ADD_2` 参与 T 卖出，目标价为各自买入价乘以 `1 + t_profit_rate`。
9. 默认不强制止损；当价格低于 `base_price * (1 + stop_add_drop)` 时，只停止继续补仓。

A 股买入股数按 100 股一手向下取整。不足 100 股时，该笔买入不会成交。

## 日线成交假设

由于日线数据无法知道真实日内价格先后顺序，本项目使用以下成交假设：

1. 初始建仓使用建仓日开盘价成交。
2. 每天优先判断是否触发最终目标价；若触发，则按最终目标价清仓所有持仓，当天不再补仓。
3. 若未触发最终目标价，再判断补仓。
4. 如果当天最低价 `<=` 补仓触发价，则认为补仓成交。
5. 补仓成交价使用触发价，而不是最低价。
6. 补仓后，如果当天最高价 `>=` T 仓卖出目标价，则认为 T 仓卖出成交。
7. T 仓卖出价使用目标卖出价。
8. 总止盈成交价使用最终目标价。

费用处理：买入净成本包含成交金额、买入手续费和滑点成本；卖出净收入扣除卖出手续费、印花税和滑点成本。交易明细中的 `fee` 表示佣金，`tax` 表示印花税，滑点反映在 `net_amount` 和收益中。

## 输出文件

每次运行会输出到：

```text
outputs/{symbol}_{entry_date}_{end_date}/
```

包含：

- `trades.csv`：每笔买卖或跳过事件。
- `daily_records.csv`：每日持仓、权益、回撤。
- `summary.json`：总体收益、最大资金占用、最大回撤、T 交易胜率等。
- `equity_curve.png`：资金曲线。
- `drawdown_curve.png`：回撤曲线。
- `report.html`：Plotly 交互式网页报告。

`report.html` 只由命令行回测生成。本地 Web App 是现场交互看板，提交后直接在浏览器页面显示结果。

## 测试

测试使用 mock 行情数据，不依赖真实网络行情。

```bash
python -m pytest
```

覆盖内容：

- 买入股数按 100 股向下取整。
- -5% 补仓触发。
- -7% 补仓触发。
- T 仓达到 4% 卖出。
- 最终目标价 20% 清仓。
- `max_capital` 阻止继续补仓。
- 手续费、印花税和滑点计算。
- HTML 报告生成。
- 本地 Web App 首页、提交回测和错误展示。
