"""Performance measures for aligned daily simple returns."""

from itertools import combinations
from math import expm1, fsum, log, sqrt
from statistics import fmean, stdev

from .data import YEAR, require

ZERO = 1e-12


def returns(prices):
    return [b / a - 1 for a, b in zip(prices, prices[1:])]


def daily_deviation(values):
    """Apply the zero rule to the daily scale, before annualisation."""
    sd = stdev(values)
    return sd if sd >= ZERO else 0.0


def dot(a, b):
    return fsum(x * y for x, y in zip(a, b))


def centered(values):
    if min(values) == max(values):
        return [0.0] * len(values)
    mean = fmean(values)
    return [x - mean for x in values]


def ratio(a, b):
    return a / b if abs(b) >= ZERO else None


def drawdown(days, values):
    peak = values[0]
    peak_day = start = end = days[0]
    maximum = 0
    for day, value in zip(days, values):
        if value > peak:
            peak, peak_day = value, day
        loss = 1 - value / peak
        if loss >= ZERO and loss > maximum:
            maximum, start, end = loss, peak_day, day
    return {"fraction": maximum, "peak": start, "trough": end}


def benchmark_stats(daily, bench, rates):
    excess = [x - r for x, r in zip(daily, rates)]
    market = [x - r for x, r in zip(bench, rates)]
    x = centered(market)
    # Test daily standard deviations, not their squared sums.
    beta = None
    if daily_deviation(bench) and daily_deviation(market):
        beta = dot(x, centered(excess)) / dot(x, x)
    alpha = None if beta is None else YEAR * (fmean(excess) - beta * fmean(market))
    active = [r - b for r, b in zip(daily, bench)]
    tracking = daily_deviation(active) * sqrt(YEAR)
    return {"beta": beta, "annualised_alpha": alpha, "tracking_error": tracking,
            "information_ratio": ratio(YEAR * fmean(active), tracking)}


def performance(days, values, rates, benchmark=None):
    daily = returns(values)
    n = len(daily)
    require(n >= 2, "Use at least two daily returns.", "too_few_observations")
    excess = [x - r for x, r in zip(daily, rates)]
    reward = fmean(excess) * sqrt(YEAR)
    downside = sqrt(fsum(min(0, x)**2 for x in excess) / n)
    sd = stdev(daily)
    annual = expm1(log(values[-1] / values[0]) * YEAR / n)
    loss = drawdown(days, values)
    # Finite-sample corrections for the third and fourth standardised moments.
    z = [x / sd for x in centered(daily)] if sd >= ZERO else []
    skew = kurt = None
    if z and n >= 3:
        skew = n * fsum(v**3 for v in z) / ((n - 1)*(n - 2))
    if z and n >= 4:
        kurt = (n*(n+1)*fsum(v**4 for v in z)/(n-1) - 3*(n-1)**2) / ((n-2)*(n-3))
    result = {
        "days": n, "total_return": values[-1] / values[0] - 1,
        "annualised_return": annual, "annualised_volatility": sd * sqrt(YEAR),
        "sharpe": ratio(reward, stdev(excess)), "sortino": ratio(reward, downside),
        "max_drawdown": loss, "calmar": ratio(annual, loss["fraction"]),
        "skewness": skew, "excess_kurtosis": kurt,
        "up_day_share": sum(x > 0 for x in daily) / n,
    }
    for key, value in (("best_day", max(daily)), ("worst_day", min(daily))):
        result[key] = {"date": days[daily.index(value) + 1], "return": value}
    if benchmark is not None:
        result.update(benchmark_stats(daily, benchmark, rates))
    return result


def correlation(prices):
    vectors = {s: centered(returns(p)) for s, p in prices.items()}
    lengths = {s: sqrt(dot(v, v)) for s, v in vectors.items()}
    valid = {s for s, v in vectors.items() if lengths[s] >= ZERO * sqrt(len(v)-1)}
    matrix = {s: {s: 1 if s in valid else None} for s in prices}
    pairs = []
    for a, b in combinations(prices, 2):
        value = None
        if a in valid and b in valid:
            value = dot(vectors[a], vectors[b]) / (lengths[a] * lengths[b])
            pairs.append({"symbols": [a, b], "correlation": value})
        matrix[a][b] = matrix[b][a] = value
    return {"matrix": matrix, "highest_pair": max(pairs, key=lambda p: p["correlation"], default=None),
            "lowest_pair": min(pairs, key=lambda p: p["correlation"], default=None)}
