"""Read a bounded UTF-8 price table inside the current project."""

import csv
import io
import os
import re
import stat
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..rpc import ToolError
from .data import LOCAL, Dataset, check_date, require

LIMIT = 20_000_000
SUFFIXES = (".csv", ".tsv", ".txt")
INVALID = "not_a_price_file"


def _read(path):
    try:
        base = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve(strict=True)
        requested = base / path
        target = requested.resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise ToolError("outside_project", "Choose a file inside the project folder.")
        for item in (requested, target):
            require(item.suffix.lower() in SUFFIXES, "Use a CSV, TSV or TXT price file.", INVALID)
            require(not re.search(r"(^|[._-])(credentials?|secrets?|tokens?|passwords?|api[_-]?keys?)([._-]|$)",
                                  item.name, re.I), "Choose a price file.", INVALID)
        info = target.stat()
        require(stat.S_ISREG(info.st_mode), "Choose a regular price file.", INVALID)
        require(info.st_size <= LIMIT, "The price file exceeds 20 MB.", "too_large")
        with target.open("rb") as stream:
            content = stream.read(LIMIT + 1)
        require(len(content) <= LIMIT, "The price file exceeds 20 MB.", "too_large")
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ToolError("unreadable", "Save the price file in UTF-8.")
    except (OSError, RuntimeError, ValueError):
        raise ToolError("unreadable", "The price file could not be read.")


def _symbol(text):
    require(0 < len(text) <= 100 and text.isprintable(), "Use short, non-empty symbol names.", INVALID)
    return text


def _parse(content, args):
    header = content.partition("\n")[0]
    delimiter = "\t" if "\t" in header else ","
    rows = csv.reader(io.StringIO(content, newline=""), delimiter=delimiter, strict=True)
    names = [v.strip() for v in next(rows, [])]
    keys = [s.casefold() for s in names]
    date_key = args.get("date_column", "date").casefold()
    require(len(names) >= 2 and date_key in keys and len(set(keys)) == len(keys),
            "Use unique column names and include the date column.", INVALID)
    date_col = keys.index(date_key)
    price_key = "price" if "price" in keys else "close"
    long_columns = {"symbol", price_key, date_key}
    form = args.get("format", "auto")
    if form == "auto":
        form = "long" if long_columns.issubset(keys) else "wide"
    if form == "long":
        require(len(long_columns) == 3 and long_columns.issubset(keys),
                "Long files need date, symbol and price or close columns.", INVALID)
        symbol_col, price_col = keys.index("symbol"), keys.index(price_key)
        prices = {}
    else:
        columns = {i: _symbol(s) for i, s in enumerate(names) if i != date_col}
        require(len(columns) <= 200, "Use at most 200 symbols.", "too_large")
        prices = {s: {} for s in columns.values()}

    problems = dict(gaps=0, duplicates=0, nonpositive_prices=0, unsorted_dates=0)
    dates = set()
    previous = ""
    count = 0
    for row in rows:
        if not row:
            continue
        count += 1
        require(count <= 200_000, "Use at most 200,000 rows.", "too_large")
        require(len(row) == len(names), "Each row must match the header.", INVALID)
        day = row[date_col].strip()
        check_date(day)
        dates.add(day)
        problems["unsorted_dates"] += day < previous
        previous = day
        if form == "long":
            cells = [(_symbol(row[symbol_col].strip()), row[price_col])]
        else:
            cells = ((s, row[i]) for i, s in columns.items())
        for symbol, text in cells:
            series = prices.setdefault(symbol, {})
            require(len(prices) <= 200, "Use at most 200 symbols.", "too_large")
            if day in series:
                problems["duplicates"] += 1
            price = Decimal(text) if text.strip() else None
            if price is not None:
                require(price.is_finite(), "Use finite numeric prices.", INVALID)
                require(1e-9 <= float(price) <= 1e15,
                        f"Price for {symbol} on {day} must be between 1e-9 and 1e15.",
                        "price_out_of_range")
            if day not in series or price is not None:
                series[day] = price

    days = sorted(dates)
    for series in prices.values():
        for day in [d for d, p in series.items() if p is None]:
            del series[day]
        problems["gaps"] += len(days) - len(series)
    require(prices and all(prices.values()), "Each symbol needs a positive price.", INVALID)
    first, last = map(date.fromisoformat, (days[0], days[-1]))
    weeks, rest = divmod((last - first).days + 1, 7)
    weekdays = 5 * weeks + sum((first.weekday() + i) % 7 < 5 for i in range(rest))
    problems["missing_weekdays"] = weekdays - sum(date.fromisoformat(d).weekday() < 5 for d in days)
    return days, prices, count, problems


def load(args):
    if "name" in args:
        name = "local:" + args["name"]
    else:
        stem = re.sub("[^a-z0-9_-]", "-", Path(args["path"]).stem.lower())[:40]
        name = "local:" + (stem if stem.strip("-_") else "prices")
    require(6 < len(name) <= 261 and name.isprintable(), "Use a dataset name of 1 to 255 characters.")
    require(name in LOCAL or len(LOCAL) < 8, "This process already has eight local datasets.",
            "too_large")
    content = _read(args["path"])
    try:
        days, prices, rows, problems = _parse(content, args)
    except (ValueError, InvalidOperation, csv.Error):
        raise ToolError(INVALID, "Use a table of dates and numeric prices.")
    except ToolError as exc:
        if exc.code == "invalid_date":
            raise ToolError(INVALID, exc.message)
        raise
    data = Dataset(name, days, prices)
    lo, hi = data.window(args)
    if lo or hi < len(days):
        data.dates = days[lo:hi]
        require(all(any(d in series for d in data.dates) for series in prices.values()),
                "Each symbol needs a price in the requested period.", INVALID)
    LOCAL[name] = data
    return data, {"dataset": name, "symbols": sorted(prices), "start": data.dates[0],
                  "end": data.dates[-1], "rows": rows, "problems": problems}
