---
description: Explore synthetic sample data in five minutes
---

Use this plugin's `quant` server for five calls. No CLI or sign-in is needed. Collect the results before answering. Use the same two symbols and full sample period for steps 2–4.

1. Call `sample_catalog` without arguments. Pick the first two distinct fictional instruments. Give their symbols, dates and how the sample was made.
2. Call `series_stats` with those `symbols` and `dataset` set to `sample`. Show total returns and maximum drawdowns with dates.
3. Call `backtest` with the same inputs, `strategy` set to `sma_crossover`, `params` set to `{"fast":20,"slow":100}`, `cost_bps` 5 and `split` 0.7. Show a small table of returns and maximum drawdowns. Put in-sample and out-of-sample numbers beside equal-weight buy-and-hold over the same periods. Explain the next-close delay, costs and fixed parameters.
4. Call `portfolio_risk` with `dataset` set to `sample`, `weights` mapping each symbol to 0.5, `confidence` 0.95, `horizon_days` 1 and `method` set to `both`. Compare the two one-day loss estimates.
5. Call `option_price` with `{"kind":"call","spot":100,"strike":100,"rate":0.02,"dividend_yield":0,"years":1,"volatility":0.2}`. Show the model price and delta. Identify these illustrative terms as “your inputs only”. No sample prices enter this calculation.

Give one short walkthrough. State the `data.label` for each source and the common `boundary` once. Say “synthetic sample data” for steps 1–4. Include only the `assumptions` that matter for the figures shown. For a null number say “not defined” with the stated reason. Never fill it in. Stop at research and simulation for human review. No verdict, advice, forecasts or orders.

If a tool is missing, the server may not have started. It needs Python 3.9 or newer as `python3`. Explain any failure and stop. Never invent results.
