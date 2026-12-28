"""Loss quantiles and contributions to portfolio variance."""

from decimal import Decimal
from math import ceil, fsum, prod, sqrt
from statistics import NormalDist, fmean, stdev

from .data import YEAR, require
from .stats import ZERO, centered, dot, drawdown, returns
from .weights import check_weights, portfolio_returns


def check_history(count, horizon, method):
    if method in ("historical", "both"):
        require(count - horizon + 1 >= 20,
                f"Historical risk needs 20 horizon windows ({19+horizon} daily returns).",
                "too_few_observations")
    if method in ("parametric", "both"):
        require(count >= 20, "Parametric risk needs 20 daily returns.", "too_few_observations")


def historical(daily, confidence, horizon):
    if horizon == 1:
        windows = sorted(daily)
    else:
        gross = [1 + r for r in daily]
        windows = sorted(prod(gross[i:i+horizon]) - 1 for i in range(len(daily) - horizon + 1))
    require(windows, "Use enough returns for a full horizon window.", "too_few_observations")
    rank = ceil((1 - Decimal(str(confidence))) * len(windows))
    cutoff = windows[rank-1]
    tail = (r for r in windows if r <= cutoff)
    return {"value_at_risk": max(0, -cutoff), "expected_shortfall": max(0, -fmean(tail)),
            "windows": len(windows)}


def parametric(daily, confidence, horizon):
    normal = NormalDist()
    z = normal.inv_cdf(confidence)
    scale = stdev(daily) * sqrt(horizon)
    mean = fmean(daily) * horizon
    return {"value_at_risk": max(0, z * scale - mean),
            "expected_shortfall": max(0, scale * normal.pdf(z) / (1 - confidence) - mean)}


def portfolio(days, prices, weights, confidence, horizon, method):
    weights = check_weights(weights)
    check_history(len(days) - 1, horizon, method)
    series = {s: returns(prices[s]) for s in weights}
    daily = portfolio_returns(series, weights)
    values = [1]
    for r in daily:
        require(r > -1, "The portfolio lost all its value in this period.")
        values.append(values[-1] * (1 + r))
    sd = stdev(daily)
    deviations = centered(daily)
    total = dot(deviations, deviations)
    result = {
        "weights": weights, "annualised_volatility": sd * sqrt(YEAR),
        "risk_shares": {s: w * dot(centered(series[s]), deviations) / total if sd >= ZERO else None
                        for s, w in weights.items()},
        "concentration": fsum(w*w for w in weights.values()),
        "max_drawdown": drawdown(days, values),
        "confidence": confidence, "horizon_days": horizon,
    }
    if method in ("historical", "both"):
        result["historical"] = historical(daily, confidence, horizon)
    if method in ("parametric", "both"):
        result["parametric"] = parametric(daily, confidence, horizon)
    return result
