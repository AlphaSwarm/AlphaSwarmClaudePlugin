"""Fixed coupons on regular dates, with nominal annual yields."""

from decimal import Decimal, localcontext
from math import isfinite

from .data import require


def _yield(face, coupon, n, frequency, price):
    def present(y):
        return _price_derivatives(face, coupon, n, y / frequency)[0]

    lo, hi = -0.5, 5.0
    target = Decimal(str(price))
    maximum, minimum = present(lo), present(hi)
    tolerance = Decimal("1e-9")
    if abs(target - maximum) <= tolerance * maximum:
        return lo
    if abs(target - minimum) <= tolerance * minimum:
        return hi
    require(minimum <= target <= maximum, "The price requires a yield outside -0.5 to 5.", "no_yield")
    if target == present(0):
        return 0.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if present(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _price_derivatives(face, coupon, n, periodic):
    # Differentiate the annuity identity y*A(y) = 1 - (1+y)^(-n).
    # Use extra precision because near zero both differences are very small.
    with localcontext() as ctx:
        ctx.prec = 80
        y = Decimal(str(periodic))
        face, coupon = Decimal(str(face)), Decimal(str(coupon))
        if abs(y) < Decimal("1e-16") / n:
            y = Decimal(0)
        discount = (1 + y) ** (-n)
        first = -n * discount / (1 + y)
        second = n * (n + 1) * discount / (1 + y)**2
        if y:
            annuity = (1 - discount) / y
            a1 = (-first - annuity) / y
            a2 = (-second - 2*a1) / y
        else:
            annuity = Decimal(n)
            a1 = -annuity * (n + 1) / 2
            a2 = annuity * (n + 1) * (n + 2) / 3
        return (face * discount + coupon * annuity,
                face * first + coupon * a1,
                face * second + coupon * a2)


def bond(face, coupon_rate, frequency, years_to_maturity, ytm=None, price=None):
    require(0 < face <= 1e12 and 0 <= coupon_rate <= 1 and frequency in (1, 2, 4, 12),
            "Use a positive face value up to 1e12 and a coupon rate from 0 to 1 at a supported frequency.")
    require((ytm is None) != (price is None), 'Give either "yield" or "price".')
    frequency = int(frequency)
    periods = Decimal(str(years_to_maturity)) * frequency
    n = round(periods)
    require(1 <= n <= 1200 and abs(periods-n) <= Decimal("1e-6"),
            "Use a whole number of coupon periods from 1 to 1200.")
    coupon = Decimal(str(face)) * Decimal(str(coupon_rate)) / frequency
    if price is not None:
        ytm = _yield(face, coupon, n, frequency, price)
    require(-.5 <= ytm <= 5, "Use a yield from -0.5 to 5.")
    periodic = ytm / frequency
    value, first, second = _price_derivatives(face, coupon, n, periodic)
    require(0 < float(value) and isfinite(float(value)),
            "The bond price is outside the supported numerical range.", "numeric_range")
    modified = float(-first / (value * frequency))
    return {
        "face": face, "coupon_rate": coupon_rate, "frequency": frequency,
        "years_to_maturity": n / frequency,
        "price": float(value), "yield": ytm, "macaulay_duration": modified * (1 + periodic),
        "modified_duration": modified, "convexity": float(second / (value * frequency**2)),
        "dv01": float(-first / (frequency * 10000)),
    }
