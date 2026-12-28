# AlphaSwarm Quant for Claude Code

Explore a synthetic market, analyze your own prices or simulate a fixed rule.
The local examples need no AlphaSwarm account. This is a prototype.
Field use is not yet proven.

## Start with the sample

Use Claude Code and Python 3.9 through 3.13, available as `python3`.
Add the marketplace from its public repository and install the plugin.

```sh
claude plugin marketplace add AlphaSwarm/AlphaSwarmClaudePlugin
claude plugin install alphaswarm-quant@alphaswarm
```

From a downloaded copy, give the folder that contains this README instead:
`claude plugin marketplace add /path/to/folder`.
Source and issues: <https://github.com/AlphaSwarm/AlphaSwarmClaudePlugin>.

In Claude Code, try `/alphaswarm-quant:status` and `/alphaswarm-quant:demo`.
Or follow the [six questions](docs/demo.md) one at a time.

Read the [plugin guide](plugins/alphaswarm-quant/README.md) for local files
and workspace access. Sign in to `alphaswarm-cli` yourself in your terminal.
Never share sign-in details in chat.
The CLI talks to your deployment and may start a local controller and cache
results. Use a dataset ID for lookups. The dataset list needs JSON output
from the CLI. A table gives an unreadable answer (`unreadable_answer`).

Results are for research and simulation. Review them yourself.
There is no investment advice or order placement. See [limits](docs/boundary.md).

Licensed under [Apache-2.0](LICENSE).
