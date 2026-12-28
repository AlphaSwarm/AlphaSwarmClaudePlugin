"""Loss quantiles and contributions to portfolio variance."""

from decimal import Decimal
from fractions import Fraction
from math import ceil, fsum, prod, sqrt, ulp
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


def _exact_window(prices, weights, start, horizon):
    """Resolve ambiguous ties from the original closes, without rounding returns."""
    growth = Fraction(1)
    for day in range(start, start + horizon):
        growth *= 1 + sum(Fraction(str(w)) * (Fraction(str(prices[s][day+1])) /
                                            Fraction(str(prices[s][day])) - 1)
                          for s, w in weights.items())
    return growth - 1


def historical(daily, confidence, horizon, prices=None, weights=None):
    if horizon == 1:
        windows = sorted((r, i) for i, r in enumerate(daily))
    else:
        gross = [1 + r for r in daily]
        windows = sorted((prod(gross[i:i+horizon]) - 1, i) for i in range(len(daily) - horizon + 1))
    require(windows, "Use enough returns for a full horizon window.", "too_few_observations")
    rank = ceil((1 - Decimal(str(confidence))) * len(windows))
    cutoff = windows[rank-1][0]
    # Equal compound returns can differ by a few rounding bits. Recheck only
    # windows near the cutoff and keep the original returns for the mean.
    tolerance = 0 if horizon == 1 and prices is None else 4 * horizon * ulp(1 + abs(cutoff))
    near, tail = [], []
    for r, i in windows:
        if abs(r - cutoff) <= tolerance:
            near.append((r, i))
        elif r < cutoff:
            tail.append(r)
        else:
            break
    if prices is not None and len(near) > 1 and near[0][0] != near[-1][0]:
        ordered = sorted((_exact_window(prices, weights, i, horizon), r) for r, i in near)
        threshold = ordered[rank - len(tail) - 1][0]
        tail.extend(r for exact, r in ordered if exact <= threshold)
    else:
        tail.extend(r for r, _ in near)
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
        result["historical"] = historical(daily, confidence, horizon, prices, weights)
    if method in ("parametric", "both"):
        result["parametric"] = parametric(daily, confidence, horizon)
    return result
