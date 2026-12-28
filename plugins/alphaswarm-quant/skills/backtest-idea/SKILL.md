---
name: backtest-idea
description: Use this skill whenever someone wants to test, backtest or simulate a trading idea, hunch, strategy or rule on price history, or to compare one with buy-and-hold, and whenever they ask whether such an idea works or is worth trading. Load it before calling the backtest tool. It maps the idea to one fixed rule, reports in-sample and out-of-sample results beside buy-and-hold, and gives no verdict.
---

# Simulate one fixed rule

Use this plugin's `quant` server. Establish the data, dates and symbols first. For the sample, call `sample_catalog` without arguments and use returned `SYN-` symbols. For a project price file, call `load_prices` with its `path`. Check coverage and problems. Use the returned dataset name. Never substitute data or read credentials.

Map the idea to one `strategy` and its `params`. Ask about ambiguous choices. If no rule fits, explain why and stop.

- `buy_and_hold` uses an empty `params` object.
- `sma_crossover` uses `fast` (5–100) below `slow` (20–300), with equal capital per symbol.
- `momentum` uses `lookback_days` (20–252), `top_n` (1 through the symbol count) and `rebalance_days` (5–63).
- `mean_reversion` uses `lookback_days` (5–60), `entry_z` (0.5–3) and `exit_z` (0–1) per symbol.
- `rebalance` uses `weights` or equal weights and `rebalance_days` (5–252).

State the rule and inputs. Call `backtest` with `strategy`, `params`, `symbols`, `dataset`, optional `start` and `end`, `cost_bps` (0–100, default 5) and `split` (0.5–0.9, default 0.7, or YYYY-MM-DD). Require at least 60 days on each side. Keep parameters fixed across the split. Never tune on the held-out period.

Explain daily closes. A signal at today's close trades at the next close. Costs apply to traded value. Positions are long only, unleveraged and may include fractional shares. Cash earns zero. Exclude dividends, taxes, borrow and market impact.

Show whole-period, in-sample and out-of-sample statistics side by side for the rule and equal-weight buy-and-hold of the same symbols. Include trades, annual turnover and costs. State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. Keep up to ten significant digits. Never invent precision. For a null number say “not defined” with the stated reason. Never fill it in. Say “synthetic sample data” for demo data. Stop at simulation for human review. Give no verdict, prediction, advice or order.

On `ok: false`, report the error and stop. A missing tool may mean the server failed to start. It needs Python 3.9 or newer as `python3`. Report `cli_not_installed` or `signed_out` for workspace requests. Leave sign-in to the person in their terminal. This simulation needs no account.
