# AlphaSwarm Quant

Use Claude Code for research and simulation. This prototype needs Python
3.9 through 3.13 as `python3` to start the `quant` server. Field use is not yet
proven. With the local `alphaswarm` marketplace added, install it in a terminal.

```sh
claude plugin install alphaswarm-quant@alphaswarm
```

## Without an AlphaSwarm account

Try `/alphaswarm-quant:status` to check Python, the server and account access.
Start `/alphaswarm-quant:demo` to explore synthetic sample data and price an
option from supplied terms.
The `tour` skill explains what you can use. The `quant-research-guide` agent
routes research questions to the skills.

| Skill | What to ask for |
| --- | --- |
| `analyze-performance` | List the synthetic sample with `sample_catalog`. Read a local file with `load_prices`. Compare returns and drawdowns with `series_stats` and daily returns with `correlation`. |
| `backtest-idea` | Run `backtest` on a fixed rule. Compare both sides of the split with buy-and-hold. |
| `portfolio-risk` | Calculate weights with `weight_scheme`, estimate losses with `portfolio_risk` and measure exposures with `factor_exposure`. |
| `price-derivatives` | Calculate an option price and sensitivities with `option_price` or price and duration with `bond_math`. |
| `fit-check` | Review the open repository’s file names and manifests for up to five findings. |

Use `/alphaswarm-quant:backtest` followed by your idea or `/alphaswarm-quant:risk`
followed by weights that sum to one. Simulations use `buy_and_hold`,
`sma_crossover`, `momentum`, `mean_reversion` or `rebalance`.

For your own prices, use a UTF-8 `.csv`, `.tsv` or `.txt` file inside the project.
The limits are 20 MB, 200,000 rows and 200 symbols. Use the `local:<name>`
that `load_prices` returns while the server runs. It holds up to eight local
datasets. For local factors, choose `factor_symbols` from your own file.

## Check your connection

Use `connect-account` to check status. Sign in to `alphaswarm-cli` yourself
in your terminal. Never paste sign-in details in chat.
Once signed in, use `browse-workspace` to read examples, agents, runs,
datasets and platform status. For lookups and previews, put the dataset ID
in the `name` field. The dataset list needs JSON from `data datasets list`.
A table gives an unreadable answer (`unreadable_answer`).

The plugin contacts no host directly. The CLI talks to your deployment.
It may start a local controller and cache results as it does on its own.
The client tools were checked against CLI commit
`99be0c4b9bc8a3425f599533faecc8ba2b3a4161`.

Put the same CLI on `PATH` for shell commands.
Use `workflow-preview` to inspect the no-trade committee workflow without a run.

Only you can start `/alphaswarm-quant:company-primer` for research (declared
cap $1.00) or `/alphaswarm-quant:strategy-loop` for simulation (declared cap
$2.00). Confirm in the same conversation. Review the shell command. A run may
cost money and creates a record. The guard reads the literal shell text.
It cannot see program names supplied only at run time by variables set
elsewhere, earlier aliases or previously defined functions.

Review all results and assumptions yourself. No investment advice, order,
trading, deployment, configuration change or prediction of future performance.
