"""Keep dates, closes and return-ending dates aligned."""

import csv
import difflib
import json
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

from ..rpc import ToolError

DATA = Path(__file__).resolve().parent.parent / "data"
LOCAL = {}
YEAR = 252


def require(condition, message, code="invalid_arguments"):
    if not condition:
        raise ToolError(code, message)


def check_date(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    except (TypeError, ValueError):
        pass
    raise ToolError("invalid_date", "Use a valid calendar date in YYYY-MM-DD form.")


def check_names(names, available):
    require(len(names) == len(set(names)), "List each symbol only once.")
    for name in names:
        if name not in available:
            matches = difflib.get_close_matches(name, available, n=3)
            hint = "close matches include " + ", ".join(matches) if matches else "check the dataset catalog"
            raise ToolError("unknown_symbol", f"Unknown symbol, {hint}.")


@dataclass
class Dataset:
    name: str
    dates: list
    prices: dict
    rates: list = field(default_factory=list)
    factors: dict = field(default_factory=dict)
    catalog: dict = field(default_factory=dict)

    @property
    def local(self):
        return self.name != "sample"

    def window(self, args):
        start = args.get("start", self.dates[0])
        end = args.get("end", self.dates[-1])
        check_date(start)
        check_date(end)
        if not self.dates[0] <= start <= end <= self.dates[-1]:
            period = "the local date range" if self.local else f"{self.dates[0]} to {self.dates[-1]}"
            raise ToolError("invalid_date", f"Use an ordered period within {period}.")
        lo, hi = bisect_left(self.dates, start), bisect_right(self.dates, end)
        require(lo < hi, "There are no closes in this period.", "too_few_observations")
        return lo, hi

    def select(self, args, names, exact=False):
        lo, hi = self.window(args)
        days = self.dates[lo:hi]
        check_names(names, self.prices)
        require(len(days) >= 3, "Use at least three daily closes.", "too_few_observations")
        try:
            prices = {s: [self.prices[s][day] for day in days] for s in names}
            if self.local and not exact:
                prices = {s: list(map(float, path)) for s, path in prices.items()}
        except KeyError:
            raise ToolError("missing_prices", "A requested price is missing, so choose a complete period.")
        if self.local:
            rates = [args.get("risk_free_rate", 0) / YEAR] * (len(days) - 1)
        else:
            require("risk_free_rate" not in args, "The sample already has a daily risk-free rate.")
            rates = self.rates[lo + 1:hi]
        factors = {f: values[lo + 1:hi] for f, values in self.factors.items()}
        return days, prices, rates, factors


@lru_cache(maxsize=1)
def sample():
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    names = [a["symbol"] for a in catalog["instruments"]] + [catalog["market"]]
    prices = {s: {} for s in names}
    factors = {f: [] for f in catalog["factors"]}
    days, rates = [], []
    with (DATA / "daily.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            day = row["date"]
            days.append(day)
            rates.append(float(row["RF"]))
            for f in factors:
                factors[f].append(float(row[f]))
            for symbol in names:
                prices[symbol][day] = float(row[symbol])
    return Dataset("sample", days, prices, rates, factors, catalog)


def dataset(name):
    if name == "sample":
        try:
            return sample()
        except (OSError, ValueError, KeyError, csv.Error):
            raise ToolError("unreadable", "The bundled synthetic sample could not be read.")
    require(name in LOCAL, "Use the synthetic sample or a dataset name returned by load_prices.",
            "unknown_dataset")
    return LOCAL[name]
