# Five minutes with synthetic sample data

Start a Claude Code session with `alphaswarm-quant` installed.
You need `python3` and no AlphaSwarm account. Field use is not yet proven.
Ask these six questions in order. Keep the same two symbols throughout.

| Ask Claude | Tool | Look for |
| --- | --- | --- |
| What is in the synthetic sample? Show the first two instruments and keep their symbols for the next questions. | `sample_catalog` | The symbols, sectors, dates, factors and how the sample was made. |
| How did those two series vary over time? Compare each with SYN-MARKET. | `series_stats` | Returns, annualized volatility, the largest fall from a peak and its dates, and beta against the index. |
| How closely did their daily returns move together? | `correlation` | A matrix and the highest and lowest pair. With two symbols there is only one pair. |
| Suppose each has half the weight. Estimate one-day risk at 95% confidence with both methods. | `portfolio_risk` | Historical and normal estimates of value at risk and expected shortfall, plus each holding’s share of risk. |
| How much did the three sample factors explain for the first symbol? | `factor_exposure` | Loadings for MKT, SIZE and VALUE, their standard errors, the number of days and R². |
| Simulate a 20-day and 100-day moving average crossover on both symbols. Use 5 basis points of costs and a 70% split. | `backtest` | The `sma_crossover` results on each side of the split, the equal-weight buy-and-hold comparison, turnover and costs. |

Each answer should identify the **synthetic sample data**, the assumptions and
the limits. In the simulation a signal at one close trades at the next close.
The rule stays fixed across the split. No result predicts future performance.

For a guided tour, use `/alphaswarm-quant:demo`. It covers `sample_catalog`,
`series_stats`, `backtest`, `portfolio_risk` and `option_price`. The option
calculation uses only the terms you supply. It needs no price history.
If tools are missing, try `/alphaswarm-quant:status` and check that `python3`
is version 3.9 or newer.
