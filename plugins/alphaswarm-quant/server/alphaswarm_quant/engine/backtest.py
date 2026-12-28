"""Close-to-close simulation. Signals see only prices through their own date."""

from bisect import bisect_left
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import fsum

from ..rpc import checked_arguments
from .data import YEAR, check_date, require
from .stats import performance
from .weights import check_weights

# Each tuple gives the minimum, maximum and default, in that order.
RULES = {
    "buy_and_hold": {},
    "sma_crossover": {"fast": (5, 100, 20), "slow": (20, 300, 50)},
    "momentum": {"lookback_days": (20, 252, 60), "top_n": (1, 12, 1),
                 "rebalance_days": (5, 63, 21)},
    "mean_reversion": {"lookback_days": (5, 60, 20), "entry_z": (0.5, 3, 2),
                       "exit_z": (0, 1, 0)},
    "rebalance": {"rebalance_days": (5, 252, 21)},
}
WEIGHTS = {"type": "object", "minProperties": 1, "maxProperties": 200,
           "additionalProperties": {"type": "number", "minimum": -1, "maximum": 1}}


def parameter_schema(strategy):
    fields = {}
    for key, (low, high, default) in RULES[strategy].items():
        fields[key] = {"type": "number" if key.endswith("_z") else "integer",
                       "minimum": low, "default": default}
        if high is not None:
            fields[key]["maximum"] = high
    if strategy == "rebalance":
        fields["weights"] = dict(WEIGHTS, additionalProperties={"type": "number",
                                                                 "minimum": 0, "maximum": 1})
    return {"type": "object", "properties": fields, "additionalProperties": False}


def parameters(strategy, given, symbols):
    require(strategy in RULES, "Choose one of the five supported strategies.")
    given = checked_arguments(parameter_schema(strategy), given, in_handler=True)
    params = {key: v[2] for key, v in RULES[strategy].items()}
    params.update(given)
    if strategy == "sma_crossover":
        require(params["fast"] < params["slow"], "The fast average must be shorter than the slow one.")
    if strategy == "momentum":
        require(params["top_n"] <= len(symbols), '"top_n" cannot exceed the number of symbols.')
    if strategy == "mean_reversion":
        n = params["lookback_days"]
        require(n * Fraction(str(params["entry_z"]))**2 <= (n-1)**2,
                f"The entry threshold cannot be reached with {n} closes.", "entry_never_reached")
    if "weights" in params:
        require(set(params["weights"]) == set(symbols), "Give a weight for each requested symbol only.")
        params["weights"] = check_weights(params["weights"], long_only=True)
    return params


def _sums(path, i, length, cache, key, squares=False):
    """Exact trailing totals. A simulation updates each window once per close."""
    if key not in cache:
        window = [Fraction(str(x)) for x in path[i+1-length:i+1]]
        total = sum(window)
        sum_sq = sum(x*x for x in window) if squares else 0
    else:
        total, sum_sq = cache[key]
        new, old = Fraction(str(path[i])), Fraction(str(path[i-length]))
        total += new - old
        if squares:
            sum_sq += new*new - old*old
    cache[key] = total, sum_sq
    return total, sum_sq


def _signal(i, prices, strategy, params, prior, cache=None, frozen=None):
    """Return new target fractions, or None to leave the shares alone."""
    equal = 1 / len(prices)
    if strategy == "buy_and_hold":
        return dict.fromkeys(prices, equal) if i == 0 else None
    if strategy == "rebalance":
        if i % params["rebalance_days"] == 0:
            return params.get("weights", dict.fromkeys(prices, equal))
        return None
    if strategy == "momentum":
        lag = params["lookback_days"]
        if i < lag or (i - lag) % params["rebalance_days"]:
            return None
        # Stable sorting keeps the requested symbol order for equal returns.
        def growth(s):
            return Fraction(str(prices[s][i])) / Fraction(str(prices[s][i-lag]))

        ranked = sorted(prices, key=growth, reverse=True)
        count = params["top_n"]
        selected = set(ranked[:count])
        return {s: 1 / count if s in selected else 0 for s in prices}

    length = params.get("slow", params.get("lookback_days"))
    if i + 1 < length:
        return None
    if cache is None:
        cache = {}
    target = {}
    for s, path in prices.items():
        if strategy == "sma_crossover":
            fast = params["fast"]
            short, _ = _sums(path, i, fast, cache, (s, fast))
            long, _ = _sums(path, i, length, cache, (s, length))
            active = short * length > long * fast
        else:
            n = length
            total, squares = _sums(path, i, n, cache, s, squares=True)
            variance = (squares - total*total/n) / (n-1)
            if not variance:
                target[s] = prior[s]
                if frozen is not None:
                    frozen.add(s)
                continue
            # Compare the signed deviation before squaring, so the square
            # root of the sample variance never needs a floating approximation.
            deviation = Fraction(str(path[i])) - total/n
            if prior[s]:
                limit = Fraction(str(params["exit_z"]))
                active = deviation < 0 and deviation**2 > variance * limit**2
            else:
                limit = Fraction(str(params["entry_z"]))
                active = deviation < 0 and deviation**2 >= variance * limit**2
        target[s] = equal if active else 0
    return target if target != prior else None


def _fills(held, target, wealth, fee, *, fixed_weights):
    """Fund the target after fees, leaving every omitted position untouched."""
    active = list(target)
    while active:
        fixed = fsum(v for s, v in held.items() if s not in active)
        allocation = fsum(target[s] for s in active)
        net = wealth
        # The fee is at most 1%, so the post-fee value converges in a few steps.
        for _ in range(10):
            # Supplied weights apply to the full post-fee value. For computed
            # targets, reserve enough cash for frozen or skipped positions.
            budget = net
            if not fixed_weights and allocation:
                budget = min(net, max(0, net-fixed)/allocation)
            amounts = {s: target[s] * budget for s in active}
            legs = {s: abs(amounts[s]-held[s]) for s in active}
            gross = fsum(legs.values())
            updated = wealth - gross*fee
            if net == updated:
                break
            net = updated
        placed = [s for s in active if legs[s] >= wealth * 1e-12]
        if placed == active:
            return amounts, gross
        # Removing a leg changes the cost, so recompute the remaining amounts.
        active = placed
    return {}, 0


@dataclass
class Simulation:
    equity: list
    trades: int
    yearly_turnover: float
    costs_paid: float


def simulate(prices, strategy, params, cost_bps, positions=None):
    n = len(next(iter(prices.values())))
    minimum = params.get("slow", params.get("lookback_days", 1))
    minimum += 2 if strategy == "momentum" else 1
    require(n >= minimum, "The signal needs a longer period to reach its first fill.",
            "too_few_observations")
    fee = cost_bps / 10000
    fixed_weights = strategy == "rebalance" and "weights" in params
    target = dict.fromkeys(prices, 0)
    # Mark each position relative to its last fill. Unchanged prices then
    # preserve the exact invested value without a shares-to-cash round trip.
    basis = target.copy()
    fill_price = dict.fromkeys(prices, 1)
    cache = {}
    cash, trades, costs, turnover = 1, 0, 0.0, 0.0
    equity = [cash]
    if positions is not None:
        positions.append(target)
    for day in range(1, n):
        frozen = set()
        order = _signal(day - 1, prices, strategy, params, target, cache, frozen)
        held = {s: basis[s] * (float(path[day]) / fill_price[s]) for s, path in prices.items()}
        wealth = cash + fsum(held.values())
        require(wealth > 0, "Portfolio value is outside the supported range.", "numeric_range")
        if order is not None:
            target = order
            tradable = {s: w for s, w in order.items() if s not in frozen}
            amounts, gross = _fills(held, tradable, wealth, fee, fixed_weights=fixed_weights)
            trades += len(amounts)
            costs += gross * fee
            turnover += gross / wealth
            wealth -= gross * fee
            for s, amount in amounts.items():
                held[s] = basis[s] = amount
                fill_price[s] = float(prices[s][day])
            if amounts:
                # A sum just above one leaves a small negative cash balance.
                cash = wealth - fsum(held.values())
                if not fixed_weights:
                    cash = max(0, cash)
        if positions is not None:
            positions.append(target)
        equity.append(wealth)
    return Simulation(equity, trades, turnover * YEAR / (n-1), costs)


def _statistics(days, rates, run, cut):
    # A return belongs to its ending day. Keep the previous close as the base.
    values = run.equity
    return {
        "whole": performance(days, values, rates),
        "in_sample": performance(days[:cut], values[:cut], rates[:cut-1]),
        "out_of_sample": performance(days[cut-1:], values[cut-1:], rates[cut-1:]),
        "trades": run.trades, "yearly_turnover": run.yearly_turnover,
        "costs_paid": run.costs_paid, "final_value": values[-1],
    }


def backtest(days, prices, rates, strategy, given, cost_bps, split):
    n = len(days)
    if isinstance(split, str):
        check_date(split)
        require(days[0] <= split <= days[-1], "The split date lies outside the period.", "invalid_date")
        cut = bisect_left(days, split)
    else:
        require(0.5 <= split <= 0.9, "Use a split fraction from 0.5 to 0.9.")
        cut = int(n * Decimal(str(split)))
    require(min(cut, n - cut) >= 60, "Use at least 60 closes on each side of the split.",
            "too_few_observations")
    params = parameters(strategy, given, prices)
    run = simulate(prices, strategy, params, cost_bps)
    benchmark = simulate(prices, "buy_and_hold", {}, cost_bps)
    result = _statistics(days, rates, run, cut)
    result.update({
        "strategy": strategy, "symbols": list(prices), "params": params,
        "cost_bps": cost_bps, "split": days[cut],
        "buy_and_hold": _statistics(days, rates, benchmark, cut),
        "equity_curve": [{"date": days[i], "value": run.equity[i],
                          "buy_and_hold": benchmark.equity[i]}
                         for i in (j*(n-1)//59 for j in range(60))],
    })
    return result
