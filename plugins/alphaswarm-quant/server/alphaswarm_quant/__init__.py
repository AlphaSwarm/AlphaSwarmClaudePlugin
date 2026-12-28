"""Local research and simulation tools."""

VERSION = "0.1.0"

# Claude Code keeps this text in view whenever the server is connected, also when no skill is loaded.
INSTRUCTIONS = (
    "These tools give research and simulation results for a person to review. "
    "Start with sample_catalog for the bundled synthetic sample. "
    "In each answer say once which data was used (say \"synthetic sample data\" for the bundled sample) "
    "and that the result is research and simulation, not investment advice. "
    "Give no verdict in either direction: never tell the person to trade or not to trade, to buy, sell or hold, "
    "and never call a rule or an instrument good, bad, profitable or worth trading. "
    "When asked for such a verdict, say that this plugin gives none, then report what the simulation showed "
    "and what it cannot show. "
    "Do not suggest paper trading, live trading or an order as a next step. "
    "A null value means not defined: give its stated reason and never fill in a number. "
    "When a skill of this plugin fits the request (backtest-idea, analyze-performance, portfolio-risk, "
    "price-derivatives), load it before calling the tools."
)


def main():
    from .registry import collect
    from .rpc import serve

    return serve(
        "alphaswarm-quant", VERSION, collect(),
        INSTRUCTIONS,
    )
