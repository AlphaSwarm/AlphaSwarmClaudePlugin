"""European option values with continuous rates and dividend yield."""

from decimal import Decimal, localcontext
from math import erf, erfc, exp, log, log1p, pi, sqrt

from .data import require


def _cdf(x):
    return erfc(-x / sqrt(2)) / 2


def _implied(market, intrinsic, price):
    lo, hi = 1e-6, 10.0
    if abs(market - intrinsic) <= max(1e-12, 1e-9 * intrinsic):
        return 0.0
    require(market >= intrinsic, "The price is below intrinsic value.", "no_implied_volatility")
    require(market >= price(lo), "The price is below the lowest volatility searched.",
            "no_implied_volatility")
    require(price(hi) - market > 1e-9, "The price is at or above the highest price this model gives.",
            "no_implied_volatility")
    while hi - lo > 1e-12 * lo:
        mid = (lo + hi) / 2
        if price(mid) < market:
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
        parity = float(asset - cash)
        asset, cash = float(asset), float(cash)
    require(asset > 0 and cash > 0, "The discounted inputs are outside the supported range.", "numeric_range")
    intrinsic = max(0, sign * parity)
    forward_log = log1p(parity / cash) if abs(parity) < cash / 2 else log(asset) - log(cash)

    def terms(vol):
        width = vol * root
        if not width:
            p = float(sign * parity > 0)
            return intrinsic, p, p, 0
        d1 = forward_log / width + width / 2
        d2 = forward_log / width - width / 2
        # Price the out-of-the-money side first. The other side differs by
        # the discounted intrinsic value. At parity use erf directly.
        if parity == 0:
            premium = asset * erf(width / (2 * sqrt(2)))
        elif parity > 0:
            premium = cash * _cdf(-d2) - asset * _cdf(-d1)
        else:
            premium = asset * _cdf(d1) - cash * _cdf(d2)
        density = exp(-d1*d1/2) / sqrt(2*pi)
        return intrinsic + max(0, premium), _cdf(sign*d1), _cdf(sign*d2), density

    if market_price is not None:
        volatility = _implied(market_price, intrinsic, lambda vol: terms(vol)[0])
    require(0 <= volatility <= 10, "Use a volatility from 0 to 10.")
    price, p, q, density = terms(volatility)
    width = volatility * root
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
