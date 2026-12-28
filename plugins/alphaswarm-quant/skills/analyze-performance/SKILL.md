---
name: analyze-performance
description: Use this skill whenever someone asks how an instrument, fund or price series performed (returns, volatility, Sharpe, drawdowns, a comparison with a benchmark, or correlations), on the synthetic sample or on a price file in their project. Load it before calling series_stats, correlation or load_prices.
---

# Compare price histories

Use this plugin's `quant` server. Ask which source, symbols, dates and optional benchmark to use. Never replace missing prices with the sample.

1. For the sample, call `sample_catalog` without arguments. Use only returned `SYN-` symbols and `dataset` set to `sample`. For a named project price file, call `load_prices` with `path` and any supplied `name`, `date_column` and `format` (wide, long or auto). Accept only a UTF-8 price file in the project with a .csv, .tsv or .txt extension. Never open credentials.
2. Check `result` for coverage and problems. Flag gaps, duplicates, unsorted dates and nonpositive prices. Stop for clarification if they affect the comparison. Use the exact returned `local:<name>` in this server session. Pass the same `dataset` and optional `start` and `end` (YYYY-MM-DD) throughout.
3. Call `series_stats` with `symbols` (1–12) and optional `benchmark` from that dataset. For co-movement, call `correlation` with `symbols` (2–12). Show the requested statistics, period, units and drawdown dates. Distinguish total from annualised returns. Name the extreme pairs when available.

State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. Keep up to ten significant digits. Never invent precision. For a null number say “not defined” with the stated reason. Never fill it in. Say “synthetic sample data” for demo data. Stop at historical research for human review. Give no advice, predictions or orders.

On `ok: false`, report the error and stop the affected comparison. If a tool is missing, the server may not have started. It needs Python 3.9 or newer as `python3`. Report `cli_not_installed` or `signed_out` for workspace requests. Only the person signs in from their terminal. Local analysis needs no account.
