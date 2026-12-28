"""Ordinary least squares with an intercept and classical standard errors."""

from math import fsum, sqrt
from statistics import fmean

from .data import YEAR, require
from .stats import ZERO, centered, dot

PIVOT_TOLERANCE = 1e-8


def _solve(r, y):
    solution = [0.0] * len(y)
    for i in reversed(range(len(y))):
        solution[i] = (y[i] - dot(r[i], solution)) / r[i][i]
    return solution


def _qr(columns):
    """Pivoted QR on centred unit-length columns. The initial norm is one."""
    coefficients = {name: [0.0] * len(columns) for name in columns}
    q, order = [], []
    remaining = dict(columns)
    for i in range(len(columns)):
        pivot = max(remaining, key=lambda name: dot(remaining[name], remaining[name]))
        vector = remaining.pop(pivot)
        length = sqrt(dot(vector, vector))
        require(length >= PIVOT_TOLERANCE, "Use factors with independent variation.", "singular_factors")
        unit = [v / length for v in vector]
        coefficients[pivot][i] = length
        order.append(pivot)
        q.append(unit)
        for name, values in remaining.items():
            # A second pass removes roundoff left by the first projection.
            for _ in range(2):
                projection = dot(values, unit)
                coefficients[name][i] += projection
                values = [v - projection*u for v, u in zip(values, unit)]
            remaining[name] = values
    r = list(zip(*(coefficients[name] for name in order)))
    return order, q, r


def fit(excess, factors):
    n, k = len(excess), len(factors)
    require(n > k+1, f"Use at least {k+2} daily returns for this regression.", "too_few_observations")
    require(all(len(x) == n for x in factors.values()), "Align all the factor returns by date.")
    lengths, columns = {}, {}
    for name, values in factors.items():
        vector = centered(values)
        length = sqrt(dot(vector, vector))
        require(length >= ZERO * sqrt(n-1), "Use factors with nonzero variation.", "singular_factors")
        lengths[name] = length
        columns[name] = [v / length for v in vector]

    order, q, r = _qr(columns)
    y = centered(excess)
    projected = [dot(col, y) for col in q]
    beta = [b / lengths[s] for b, s in zip(_solve(r, projected), order)]
    means = [fmean(factors[s]) for s in order]
    alpha = fmean(excess) - dot(means, beta)
    residuals = [v - dot(row, projected) for v, row in zip(y, zip(*q))]
    sse, total = dot(residuals, residuals), dot(y, y)
    flat = sqrt(total / (n-1)) < ZERO
    if sse <= 1e-18 * total:
        sse = 0.0

    # Undo column scaling for the covariance and transform the centred
    # intercept back to a regression on the original factor returns.
    variance = sse / (n-k-1)
    inverse = [_solve(r, [int(i == j) for i in range(k)]) for j in range(k)]
    errors = [sqrt(dot(row, row) * variance) / lengths[s] for s, row in zip(order, zip(*inverse))]
    offsets = [m / lengths[s] for m, s in zip(means, order)]
    alpha_error = sqrt(variance * (1/n + fsum(dot(offsets, col)**2 for col in inverse)))
    def t_value(coefficient, error):
        return None if flat or error == 0 else coefficient / error

    return {
        "days": n, "loadings": dict(zip(order, beta)),
        "standard_errors": dict(zip(order, errors)),
        "t_values": {s: t_value(b, se) for s, b, se in zip(order, beta, errors)},
        "annualised_alpha": YEAR * alpha, "annualised_alpha_standard_error": YEAR * alpha_error,
        "alpha_t_value": t_value(alpha, alpha_error),
        "r_squared": None if flat else 1 - sse / total,
    }
