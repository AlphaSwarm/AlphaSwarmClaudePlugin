---
name: price-derivatives
description: Use this skill whenever someone asks for an option price, Greeks or implied volatility, or for a bond's price, yield, duration or convexity, from terms they supply. Load it before calling option_price or bond_math.
---

# Price from supplied terms

Use this plugin's `quant` server. Ask for missing terms, units and rate conventions. Confirm conversions to decimal rates. Never invent a quote or fetch market data.

1. For a European option, call `option_price` with `kind` (call or put), `spot`, `strike`, `rate`, `dividend_yield`, either `years` or `days` (365 per year), and either `volatility` or `market_price`. State the Black-Scholes-Merton assumptions of constant volatility, rate and continuous dividend yield. Report model price, parity, delta, gamma, daily theta, vega per volatility point and rho per rate point. Include implied volatility if solved.
2. For a fixed-coupon bond, call `bond_math` with `face`, `coupon_rate`, `frequency` (1, 2, 4 or 12 per year), `years_to_maturity` and either `yield` or `price`. Explain coupon-date valuation and discounting at a single yield. Report clean price, yield to maturity, Macaulay and modified duration, convexity and the value of one basis point.

State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. Keep up to ten significant digits. Never invent precision. For a null number say “not defined” with the stated reason. Never fill it in. Distinguish supplied terms from model outputs. Both tools report `data.source` as “your inputs only”. No price history was used. Reserve “synthetic sample data” for actual sample data, never for these calculations. Stop at research for human review. Never imply a future return, recommend a trade or place an order.

On `ok: false`, give the error and stop. If a tool is missing, the server may not have started. It needs Python 3.9 or newer as `python3`. Report `cli_not_installed` or `signed_out` for workspace access only. These calculations need no account. Never handle credentials or sign in for anyone.
