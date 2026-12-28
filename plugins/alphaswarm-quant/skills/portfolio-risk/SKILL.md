---
name: portfolio-risk
description: Use this skill whenever someone asks about the risk of a portfolio or a set of weights (volatility, value at risk, expected shortfall, each holding's share of risk, factor exposure), or for an equal or inverse-volatility weighting on past prices. Load it before calling portfolio_risk, factor_exposure or weight_scheme.
---

# Measure a specified portfolio

Use this plugin's `quant` server. For `sample`, call `sample_catalog` without arguments and use only returned symbols. For project prices, call `load_prices` with `path`. Review problems and use the returned local name. Keep `dataset` and optional `start` and `end` fixed. Never read credentials or substitute a different dataset.

1. Ask for `weights` as a symbol-to-number map. Check each weight is between -1 and 1 and the sum is within 0.000001 of 1. Ask before changing any value. For a requested arithmetic example, call `weight_scheme` with `scheme` (`equal` or `inverse_volatility`), `symbols` (2–12) and optional `lookback_days`. Label these weights as arithmetic on past data.
2. For risk, call `portfolio_risk` with `weights`, `confidence` (0.90–0.995, default 0.95), `horizon_days` (1–20) and `method` (historical, parametric or both). Clarify unspecified choices. Show annualised volatility, drawdown, concentration and each holding's risk share. State confidence, horizon and method alongside value at risk and expected shortfall as positive fractions of value.
3. For exposure, call `factor_exposure` with either `symbol` or `weights`. Use optional `factors` with sample data only. For local prices require the person's `factor_symbols` from that file. Report loadings, uncertainty, fit, annualised alpha and days observed.

State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. Keep up to ten significant digits. Never invent precision. For a null number say “not defined” with the stated reason. Never fill it in. Say “synthetic sample data” for demo data. Stop at research for human review. Never recommend an allocation, predict losses or place orders.

On `ok: false`, explain the error and stop that calculation. A missing tool may mean the server failed to start. It needs Python 3.9 or newer as `python3`. Report `cli_not_installed` or `signed_out` for workspace access. Leave sign-in to the person in their terminal. Local calculations need no account.
