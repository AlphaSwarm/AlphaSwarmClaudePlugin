"""European option values with continuous rates and dividend yield."""

from decimal import Decimal, localcontext
from math import erf, erfc, exp, log, log1p, pi, sqrt

from .data import require


def _cdf(x):
    return erfc(-x / sqrt(2)) / 2


def _density(x):
    return exp(-x*x/2) / sqrt(2*pi)


def _implied(time_value, intrinsic, price_error):
    lo, hi = 1e-6, 10.0
    if abs(time_value) <= max(1e-12, 1e-9 * intrinsic):
        return 0.0
    require(time_value >= 0, "The price is below intrinsic value.", "no_implied_volatility")
    require(price_error(lo) <= 0, "The price is below the lowest volatility searched.",
            "no_implied_volatility")
    require(price_error(hi) > 1e-9, "The price is at or above the highest price this model gives.",
            "no_implied_volatility")
    while hi - lo > 1e-12 * lo:
        mid = (lo + hi) / 2
        if price_error(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def option(kind, spot, strike, rate, dividend_yield, years, volatility=None, market_price=None):
    require(0 < spot <= 1e12 and 0 < strike <= 1e12, "Spot and strike must be positive and at most 1e12.")
    require(-1 <= rate <= 5 and -1 <= dividend_yield <= 5, "Use rates between -1 and 5.")
    require(0 < years <= 100, "Use a positive time of at most 100 years.")
    require((volatility is None) != (market_price is None), 'Give either "volatility" or "market_price".')
    sign = 1 if kind == "call" else -1
    root = sqrt(years)
    discount = exp(-dividend_yield * years)
    # Subtract the discounted decimal inputs before converting to floats.
    # A small intrinsic value can otherwise lose most of its significant digits.
    with localcontext() as ctx:
        ctx.prec = 40
        time = Decimal(str(years))
        asset = Decimal(str(spot)) * (-Decimal(str(dividend_yield)) * time).exp()
        cash = Decimal(str(strike)) * (-Decimal(str(rate)) * time).exp()
        parity = asset - cash
        if market_price is not None:
            market = Decimal(str(market_price))
            time_value = float(market - max(0, sign * parity))
            gap = float((asset if sign == 1 else cash) - market)
        parity = float(parity)
        asset, cash = float(asset), float(cash)
    require(asset > 0 and cash > 0, "The discounted inputs are outside the supported range.", "numeric_range")
    intrinsic = max(0, sign * parity)
    forward_log = log1p(parity / cash) if abs(parity) < cash / 2 else log(asset) - log(cash)

    def deviations(width):
        center = forward_log / width
        return center + width / 2, center - width / 2

    def premium(width, d1, d2):
        # Price the out-of-the-money side first. The other side differs by
        # the discounted intrinsic value. At parity use erf directly.
        if parity == 0:
            return asset * erf(width / (2 * sqrt(2)))
        if width < 1e-4:
            # Integrate the density from d2 to d1 with Simpson's rule to
            # avoid subtracting nearly identical cumulative probabilities.
            mass = width * (_density(d2) + 4*_density(forward_log / width) + _density(d1)) / 6
            tail = _cdf(-d1 if parity > 0 else d2)
            return max(0, min(asset, cash) * mass - abs(parity) * tail)
        if parity > 0:
            return max(0, cash * _cdf(-d2) - asset * _cdf(-d1))
        return max(0, asset * _cdf(d1) - cash * _cdf(d2))

    if market_price is not None:
        def price_error(vol):
            # Compare distances from the nearer price bound. For calls and
            # puts the gap to the upper bound is the same sum of two tails.
            width = vol * root
            d1, d2 = deviations(width)
            if gap < time_value:
                return gap - (asset * _cdf(-d1) + cash * _cdf(d2))
            return premium(width, d1, d2) - time_value

        volatility = _implied(time_value, intrinsic, price_error)
    require(0 <= volatility <= 10, "Use a volatility from 0 to 10.")
    width = volatility * root
    if width:
        d1, d2 = deviations(width)
        price = intrinsic + premium(width, d1, d2)
        p, q = _cdf(sign*d1), _cdf(sign*d2)
        density = _density(d1)
    else:
        price, density = intrinsic, 0
        p = q = float(sign * parity > 0)
    kink = not width and parity == 0
    gamma = discount * density / (spot * width) if width else 0
    theta = sign * (dividend_yield * asset * p - rate * cash * q)
    theta -= asset * density * volatility / (2 * root)
    result = {
        "spot": spot, "strike": strike, "rate": rate, "dividend_yield": dividend_yield, "years": years,
        "kind": kind, "price": price, "volatility": volatility,
        "delta": None if kink else sign * discount * p,
        "gamma": None if kink else gamma,
        "vega": None if kink else asset * root * density / 100,
        "theta": None if kink else theta / 365,
        "rho": None if kink else sign * cash * years * q / 100,
        "put_call_parity": parity,
    }
    if market_price is not None:
        result["implied_volatility"] = volatility
    return result
