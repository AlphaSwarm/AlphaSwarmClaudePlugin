"""Public tool definitions and the shared research answer format."""

import math
from decimal import Decimal

from .engine import backtest, bonds, options, prices, regression, risk, stats, weights
from .engine.data import LOCAL, check_names, dataset, require
from .rpc import Tool, ToolError

BOUNDARY = "Research and simulation output for human review. Not investment advice. No order is placed."
DAILY = "Returns are simple changes between successive closes, with 252 trading days per year."
PERFORMANCE = [
    "Annual return compounds and volatility uses the sample standard deviation.",
    "Sharpe uses excess returns.",
    "Sortino uses their downside root mean square across all days.",
    "The estimators are adjusted Fisher-Pearson sample skewness and bias-corrected sample excess kurtosis.",
    "Drawdown is a positive loss from a peak.",
]
MATH = ("option_price", "bond_math")


def _round(value):
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    if isinstance(value, float) or (type(value) is int and abs(value) >= 10**10):
        require(math.isfinite(value), "These inputs exceed the numerical range.", "numeric_range")
        return float(format(value, ".10g"))
    return value


def _display_result(name, result, args):
    """Round calculated values only. Retain accepted inputs at their original precision."""
    rounded = _round(result)
    if name in MATH:
        rounded.update({key: value for key, value in args.items() if key not in COMMON})
        if name == "bond_math" and "price" not in args:
            # Round decimal halfway prices without a second binary rounding.
            rounded["price"] = float(format(Decimal(str(result["price"])), ".10g"))
    else:
        for key in ("weights", "confidence", "cost_bps"):
            if key in args:
                rounded[key] = args[key]
        if name == "backtest":
            rounded["params"].update(args.get("params", {}))
    return rounded


def _undefined(name, result, notes):
    """Explain only the missing quantities in this answer."""
    if name in ("series_stats", "backtest"):
        if name == "series_stats":
            summaries = list(result["series"].values())
        else:
            summaries = [run[key] for run in (result, result["buy_and_hold"])
                         for key in ("whole", "in_sample", "out_of_sample")]
        reasons = {
            "sharpe": "Sharpe is undefined when excess returns have zero standard deviation.",
            "sortino": "Sortino is undefined when downside deviation is zero, including no days below the risk-free rate.",
            "calmar": "Calmar is undefined when maximum drawdown is zero.",
            "beta": "Beta and annualised alpha are undefined when benchmark or benchmark excess returns have zero variation.",
            "information_ratio": "The information ratio is undefined when tracking error is zero.",
        }
        for key, message in reasons.items():
            if any(key in row and row[key] is None for row in summaries):
                notes.append(message)
        for key, title, count in (("skewness", "Skewness", 3), ("excess_kurtosis", "Excess kurtosis", 4)):
            if any(row[key] is None and row["days"] < count for row in summaries):
                notes.append(f"{title} is undefined with fewer than {count} daily returns.")
            if any(row[key] is None and row["days"] >= count for row in summaries):
                notes.append(f"{title} is undefined when daily volatility is zero.")
    elif name == "correlation":
        if any(row[s] is None for s, row in result["matrix"].items()):
            notes.append("Correlation is undefined for a series with zero daily volatility.")
        if result["highest_pair"] is None:
            notes.append("The highest and lowest pairs are undefined because no pair has a defined correlation.")
    elif name == "portfolio_risk" and any(x is None for x in result["risk_shares"].values()):
        notes.append("All risk shares are undefined because daily portfolio volatility counts as zero below 1e-12.")
    elif name == "option_price" and result["delta"] is None:
        notes.append("By convention, all Greeks are null at zero volatility when the discounted asset and strike are equal.")
    elif name == "factor_exposure":
        if result["r_squared"] is None:
            notes.append("R squared and all t-values are undefined because the explained returns are flat.")
        elif result["alpha_t_value"] is None:
            notes.append("All t-values are undefined because the fit is exact and the standard errors are zero.")


def _answer(name, data, result, notes, args):
    if name in MATH:
        mode, source = "demo", "your inputs only"
        label = "Model calculation from your inputs. No price data was used."
        notes.append("The dataset and date settings do not enter the formula.")
    elif data.local:
        mode, source = "local", "file in your project"
        label = "Local prices from " + data.name
    else:
        mode, source = "demo", "bundled synthetic sample"
        label = "Bundled synthetic sample data"
    _undefined(name, result, notes)
    return {
        "ok": True, "tool": name, "mode": mode, "data": {"label": label, "source": source},
        "result": _display_result(name, result, args), "assumptions": notes, "boundary": BOUNDARY,
    }


def _catalog(data, args):
    lo, hi = data.window(args)
    result = dict(data.catalog)
    if data.local:
        result.update({"instruments": [{"symbol": s, "name": s, "sector": "Unspecified"}
                                        for s in sorted(data.prices)],
                       "factors": [], "method": "Prices read from a file in your project."})
    result.update({"datasets": ["sample", *sorted(LOCAL)], "dataset": data.name,
                   "start": data.dates[lo], "end": data.dates[hi-1], "days": hi-lo})
    # A reader should not have to count the list: small models miscounted it in live sessions.
    result["instrument_count"] = len(result["instruments"])
    return result


def _rate_note(data, args):
    if data.local:
        return f"The daily risk-free rate is the annual rate of {args.get('risk_free_rate', 0)} divided by 252."
    return "The risk-free rate is the daily rate in the synthetic sample."


def _exposure(data, args, notes):
    require(("symbol" in args) != ("weights" in args), 'Give either "symbol" or "weights".')
    portfolio = (weights.check_weights(args["weights"]) if "weights" in args
                 else {args["symbol"]: 1})
    if data.local:
        require("factor_symbols" in args and "factors" not in args,
                'Use "factor_symbols" from your file for a local regression.')
        names = args["factor_symbols"]
        check_names(names, data.prices)
        selected = list(dict.fromkeys([*portfolio, *names]))
        notes.append("Local factors are daily returns on the named price columns.")
    else:
        require("factor_symbols" not in args, 'Use "factors" for the sample dataset.')
        names = args.get("factors", list(data.factors))
        check_names(names, data.factors)
        selected = list(portfolio)
        notes.append("MKT is the market excess return and SIZE and VALUE are synthetic factor returns.")
    # Divide the local decimal closes before converting returns to doubles.
    # Proportional price columns then produce the same regression column.
    days, paths, rates, factors = data.select(args, selected, exact=data.local)
    daily = {s: list(map(float, stats.returns(p))) for s, p in paths.items()}
    target = weights.portfolio_returns(daily, portfolio)
    x = daily if data.local else factors
    notes.extend([_rate_note(data, args),
                  "The fit uses daily excess returns at fixed weights and ordinary least squares.",
                  "Alpha and its standard error are daily values times 252.",
                  "Errors assume constant residual variance."])
    result = regression.fit([y-r for y, r in zip(target, rates)], {s: x[s] for s in names})
    return dict(result, weights=portfolio, start=days[0], end=days[-1])


def _analyse(name, data, args, notes):
    notes.extend([DAILY, "Daily deviations below 1e-12 count as zero for ratios and drawdowns below 1e-12 are zero."])
    if name == "factor_exposure":
        return _exposure(data, args, notes)
    symbols = list(args["weights"]) if name == "portfolio_risk" else args["symbols"]
    selected = symbols[:]
    if "benchmark" in args and args["benchmark"] not in selected:
        selected.append(args["benchmark"])
    if name == "portfolio_risk":
        lo, hi = data.window(args)
        risk.check_history(hi-lo-1, args.get("horizon_days", 1), args.get("method", "both"))
    days, paths, rates, _ = data.select(args, selected, exact=name == "backtest")
    if name == "series_stats":
        notes.extend([*PERFORMANCE, _rate_note(data, args)])
        benchmark = None
        if "benchmark" in args:
            benchmark = stats.returns(paths[args["benchmark"]])
            notes.extend(["Beta uses excess returns.", "Alpha and tracking error are annualised."])
        result = {"series": {s: stats.performance(days, paths[s], rates, benchmark) for s in symbols}}
        if benchmark is not None:
            result["benchmark"] = args["benchmark"]
    elif name == "correlation":
        result = stats.correlation(paths)
        notes.append("Each pair uses the same dates and the linear correlation of daily returns.")
    elif name == "weight_scheme":
        lookback = args.get("lookback_days", len(days) - 1)
        result = {"weights": weights.scheme(paths, args["scheme"], lookback),
                  "scheme": args["scheme"], "lookback_days": lookback}
        notes.extend(["These weights use arithmetic on past data.", "They are not a recommendation."])
    elif name == "portfolio_risk":
        result = risk.portfolio(days, paths, args["weights"], args.get("confidence", 0.95),
                                args.get("horizon_days", 1), args.get("method", "both"))
        notes.extend([
            "Weights reset daily.",
            "Risk shares divide each weighted covariance by portfolio variance.",
            "Concentration is the sum of squared weights.",
            "Losses are fractions of value floored at zero.",
        ])
        if "historical" in result:
            notes.append("Historical losses use overlapping compounded returns and the empirical quantile including ties.")
        if "parametric" in result:
            notes.append("The normal model scales the sample mean by days and volatility by the square root of days.")
    else:
        cost = args.get("cost_bps", 5)
        result = backtest.backtest(days, paths, rates, args["strategy"], args.get("params", {}),
                                   cost, args.get("split", 0.7))
        notes.extend([
            "Signals use daily closes.",
            "A signal at the close of day t trades at the close of day t+1.",
            f"Costs are {cost} basis points of traded value on each side, including the first entry.",
            "Orders below 1e-12 of portfolio value are skipped, uncounted and free of costs.",
            "Both paths start with one unit of cash.",
            "Cash earns nothing.",
            "Positions are long only with no leverage.",
            "Shares can be fractional.",
            "There are no dividends, taxes, borrow costs or market impact.",
            "The comparison buys equal weights at the second close and holds them.",
            "The split cuts statistics only and its date starts the out-of-sample returns.",
            "Turnover counts purchases and sales as fractions of value before costs, scaled to one year.",
            *PERFORMANCE, _rate_note(data, args),
        ])
        if args["strategy"] in ("sma_crossover", "mean_reversion"):
            notes.append("When a signal changes, each active symbol gets one equal share of capital.")
        if args["strategy"] == "mean_reversion":
            notes.append("Entry is at or below negative entry_z and exit is at or above negative exit_z.")
            notes.append("A window with no price variation leaves that symbol's share count unchanged.")
        if args["strategy"] == "momentum":
            notes.append("Equal returns are ranked in the order of the requested symbols.")
    return dict(result, start=days[0], end=days[-1])


def _run(name, args):
    notes = []
    selected = args.get("dataset", "sample")
    data = None
    if name in MATH:
        if selected != "sample" or "start" in args or "end" in args:
            dataset(selected).window(args)
    elif name != "load_prices" or selected != "sample":
        data = dataset(selected)
    if name == "load_prices":
        data, result = prices.load(args)
        notes.extend([
            "The dataset stays in this server process.",
            "Loading the same name replaces it.",
            "Counts cover the whole file.",
            "Dates are sorted and the last recorded price per date and symbol is kept.",
            "Gaps count missing prices on recorded dates.",
            "Missing weekdays can include holidays.",
            "Missing prices are never filled.",
        ])
    elif name == "sample_catalog":
        result = _catalog(data, args)
        notes.append("The sample dataset contains only synthetic prices.")
    elif name == "option_price":
        require(("years" in args) != ("days" in args), 'Give either "years" or "days".')
        years = args["years"] if "years" in args else args["days"] / 365
        result = options.option(args["kind"], args["spot"], args["strike"], args["rate"],
                                args["dividend_yield"], years, args.get("volatility"), args.get("market_price"))
        notes.extend([
            "The European option model uses constant volatility and continuous rates in decimal form.",
            "Theta is per day on a 365-day year.",
            "Vega and rho are per percentage point.",
            "Put-call parity is the call price minus the put price.",
        ])
        if "market_price" in args:
            notes.append("The volatility search runs from 1e-6 to 10 with relative precision of 1e-10.")
            if result["implied_volatility"] == 0:
                notes.append("The price carries no time value at this precision (1e-9 relative or 1e-12 absolute).")
    elif name == "bond_math":
        result = bonds.bond(args["face"], args["coupon_rate"], args["frequency"],
                            args["years_to_maturity"], args.get("yield"), args.get("price"))
        notes.extend([
            "Clean price is for the stated face value on a coupon date with fixed coupons.",
            "Annual yield compounds at the coupon frequency.",
            "Rates are decimals and durations are years.",
            "DV01 is the estimated price change in magnitude for one basis point of yield.",
        ])
        if "price" in args:
            notes.append("The yield search runs from -0.5 to 5 with a relative price tolerance of 1e-9 at each end.")
            if result["yield"] in (-.5, 5):
                notes.append(f"The price is within 1e-9 of the endpoint price in relative terms, so the yield is {result['yield']:g}.")
    else:
        result = _analyse(name, data, args, notes)
    return _answer(name, data, result, notes, args)


DATE = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}
TEXT = {"type": "string", "minLength": 1}
SYMBOL = dict(TEXT, maxLength=100)
NUMBER = {"type": "number"}
POSITIVE = dict(NUMBER, exclusiveMinimum=0)
NONNEGATIVE = dict(NUMBER, minimum=0)
RATE = dict(NUMBER, description="Annual decimal risk-free rate for a local file. Defaults to zero.")
COMMON = {"dataset": dict(TEXT, default="sample", description="sample or a local:name from load_prices."),
          "start": DATE, "end": DATE}


def _names(minimum=1):
    return {"type": "array", "items": SYMBOL, "minItems": minimum, "maxItems": 12}


def _choice(*values):
    return {"type": "string", "enum": list(values)}


def _tool(name, title, description, fields, required=()):
    schema = {"type": "object", "properties": {**COMMON, **fields}, "required": list(required),
              "additionalProperties": False}

    def handle(arguments):
        try:
            return _run(name, arguments)
        except ToolError as exc:
            uses_sample = name != "load_prices" and arguments.get("dataset", "sample") == "sample"
            if uses_sample and (name not in MATH or exc.code in ("invalid_date", "too_few_observations")):
                if "synthetic sample" not in exc.message.lower():
                    raise ToolError(exc.code, exc.message.removesuffix(".") + " (synthetic sample).") from exc
            raise
        except (ArithmeticError, ValueError):
            raise ToolError("numeric_range", "The inputs exceed the supported numerical range.")

    return Tool(name, title, description, schema, handle)


# Keep the input root a plain object. Handlers enforce the relationships
# between sibling fields, including the exact schema of the selected rule.
PARAMS = {s: backtest.parameter_schema(s) for s in backtest.RULES}
FIELDS = {k: field for schema in PARAMS.values() for k, field in schema["properties"].items()}
FIELDS["lookback_days"] = {"type": "integer", "minimum": 5, "maximum": 252}
FIELDS["rebalance_days"] = {"type": "integer", "minimum": 5, "maximum": 252, "default": 21}

TOOLS = [
    _tool("sample_catalog", "Explore the sample",
          "Start here to see available datasets, synthetic symbols, sectors, dates, factors and how prices were made.",
          {}),
    _tool("load_prices", "Read a local price file",
          "Read a project price file in wide or long format. Prices must be from 1e-9 to 1e15 inclusive. "
          "Returns the local dataset name, symbols, dates, row count and data problems.",
          {"path": dict(TEXT, description="Project CSV, TSV or TXT file with prices from 1e-9 to 1e15."),
           "name": dict(TEXT, maxLength=255), "date_column": dict(TEXT, default="date"),
           "format": dict(_choice("wide", "long", "auto"), default="auto")}, ["path"]),
    _tool("series_stats", "Measure past performance",
          "Use to measure returns, volatility, risk ratios, drawdowns and daily extremes per symbol. Add a benchmark for beta, alpha and tracking measures.",
          {"symbols": _names(), "benchmark": SYMBOL, "risk_free_rate": RATE}, ["symbols"]),
    _tool("correlation", "Compare daily returns",
          "Use to see how daily returns moved together. Returns a correlation matrix and the highest and lowest pairs.",
          {"symbols": _names(2)}, ["symbols"]),
    _tool("factor_exposure", "Estimate factor exposure",
          "Fit either symbol or weights to sample factors or local factor_symbols. Returns loadings, standard errors, t-values, R squared, annual alpha and days.",
          {"symbol": SYMBOL, "weights": backtest.WEIGHTS, "factors": dict(_names(), maxItems=3),
           "factor_symbols": _names(), "risk_free_rate": RATE}),
    _tool("weight_scheme", "Calculate weights",
          "Use for arithmetic on past prices. Returns equal or inverse-volatility weights that sum to one.",
          {"scheme": _choice("equal", "inverse_volatility"), "symbols": _names(2),
           "lookback_days": {"type": "integer", "minimum": 2}}, ["scheme", "symbols"]),
    _tool("portfolio_risk", "Measure portfolio risk",
          "Estimate volatility, loss quantiles, expected shortfall, risk shares, concentration and drawdown. "
          "Historical risk needs 20 horizon windows and parametric risk needs 20 daily returns.",
          {"weights": backtest.WEIGHTS, "confidence": dict(NUMBER, minimum=0.9, maximum=0.995, default=0.95),
           "horizon_days": {"type": "integer", "minimum": 1, "maximum": 20, "default": 1},
           "method": dict(_choice("historical", "parametric", "both"), default="both",
                          description="Historical needs horizon_days + 19 returns. Parametric needs 20 returns.")}, ["weights"]),
    _tool("backtest", "Simulate a fixed rule",
          "Simulate a rule with next-close fills. Returns whole and split statistics, equal-weight buy-and-hold, "
          "trades, costs, turnover and an equity curve. Use at least 60 days on each side.",
          {"strategy": _choice(*backtest.RULES), "symbols": _names(), "risk_free_rate": RATE,
           "params": {"type": "object", "properties": FIELDS, "additionalProperties": False,
                      "description": "Use the parameters for the named rule. Fast must be below slow. "
                                     "top_n cannot exceed the number of symbols. Rebalance defaults to equal weights. "
                                     "For n lookback days, entry_z cannot exceed (n-1)/sqrt(n).",
                      "anyOf": [dict(schema, title=s) for s, schema in PARAMS.items()]},
           "cost_bps": dict(NUMBER, minimum=0, maximum=100, default=5),
           "split": {"oneOf": [dict(NUMBER, minimum=0.5, maximum=0.9), DATE], "default": 0.7}},
          ["strategy", "symbols"]),
    _tool("option_price", "Price a European option",
          "Price a European option with decimal rates. Supply years or days and volatility or market_price. "
          "Returns price, Greeks and parity. A market price near intrinsic gives zero implied volatility. "
          "Prices too close to the model maximum cannot identify volatility.",
          {"kind": _choice("call", "put"), "spot": dict(POSITIVE, maximum=1e12),
           "strike": dict(POSITIVE, maximum=1e12), "rate": dict(NUMBER, minimum=-1, maximum=5),
           "dividend_yield": dict(NUMBER, minimum=-1, maximum=5),
           "years": dict(POSITIVE, maximum=100), "days": dict(POSITIVE, maximum=36500),
           "volatility": dict(NONNEGATIVE, maximum=10),
           "market_price": dict(NONNEGATIVE, description="Search volatility from 1e-6 to 10. Intrinsic tolerance is "
                                "1e-9 relative with a 1e-12 floor. Prices within 1e-9 of the maximum or higher are refused.")},
          ["kind", "spot", "strike", "rate", "dividend_yield"]),
    _tool("bond_math", "Price a fixed coupon bond",
          "Use yield or clean price on a coupon date. Returns price, yield, durations, convexity and the value "
          "of a basis point. Prices within 1e-9 relative to an endpoint give that endpoint yield.",
          {"face": dict(POSITIVE, maximum=1e12), "coupon_rate": dict(NONNEGATIVE, maximum=1),
           "frequency": {"type": "integer", "enum": [1, 2, 4, 12]},
           "years_to_maturity": dict(POSITIVE, maximum=1200, description="Use 1 to 1200 whole coupon periods."),
           "yield": dict(NUMBER, minimum=-.5, maximum=5),
           "price": dict(POSITIVE, description="Solve for yield from -0.5 to 5 with 1e-9 relative price tolerance at the ends.")},
          ["face", "coupon_rate", "frequency", "years_to_maturity"]),
]
