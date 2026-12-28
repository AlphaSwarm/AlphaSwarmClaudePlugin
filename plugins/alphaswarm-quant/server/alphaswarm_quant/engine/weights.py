"""Arithmetic weights for aligned series."""

from math import fsum, isfinite

from .data import require
from .stats import daily_deviation, returns


def check_weights(weights, long_only=False):
    floor = 0 if long_only else -1
    require(weights and all(type(w) in (int, float) and floor <= w <= 1 and isfinite(w)
                            for w in weights.values()),
            f"Each weight must be a number between {floor} and 1.")
    total = fsum(weights.values())
    require(1 - 1e-6 - 1e-12 <= total <= 1 + 1e-6 + 1e-12, "Weights must sum to 1 within 0.000001.")
    return weights.copy()


def scheme(prices, name, lookback=None):
    n = len(next(iter(prices.values()))) - 1
    if lookback is None:
        lookback = n
    require(2 <= lookback <= n, "Choose a lookback with at least two available returns.",
            "too_few_observations")
    raw = dict.fromkeys(prices, 1)
    if name == "inverse_volatility":
        for s, path in prices.items():
            vol = daily_deviation(returns(path[-lookback-1:]))
            require(vol > 0, f"Inverse volatility is undefined for {s} because its volatility is zero.",
                    "zero_volatility")
            raw[s] = 1 / vol
    total = fsum(raw.values())
    return {s: w / total for s, w in raw.items()}


def portfolio_returns(daily, weights):
    ordered = [daily[s] for s in weights]
    return [fsum(w*x for w, x in zip(weights.values(), row)) for row in zip(*ordered)]
