"""Regenerate the synthetic sample from a seed, including its factor model."""

import argparse
import csv
import json
import random
from datetime import date, timedelta
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path

NAMES = (
    "AURORA", "BIRCH", "COVE", "DUNE", "EMBER", "FROST",
    "GLADE", "HARBOR", "IRIS", "JADE", "KITE", "LAGOON",
)
SECTORS = ("Energy", "Materials", "Technology", "Transport")
FACTORS = ("MKT", "SIZE", "VALUE")
END = date(2026, 6, 30)


def normals(seed):
    """Polar transform. Decimal ln and sqrt round in the specified context."""
    rng = random.Random(seed)
    while True:
        x = 2 * Decimal.from_float(rng.random()) - 1
        y = 2 * Decimal.from_float(rng.random()) - 1
        radius = x*x + y*y
        if 0 < radius < 1:
            scale = (-2 * radius.ln() / radius).sqrt()
            yield x * scale
            yield y * scale


def dates():
    days = []
    day = END
    while len(days) < 1260:
        if day.weekday() < 5:
            days.append(day.isoformat())
        day -= timedelta(days=1)
    return days[::-1]


def instruments():
    for i, name in enumerate(NAMES):
        yield {
            "symbol": "SYN-" + name, "name": name.title(), "sector": SECTORS[i // 3],
            "loadings": {"MKT": (55 + 8*i)/100, "SIZE": ((i*7) % 13 - 6)/10,
                         "VALUE": ((i*5) % 13 - 6)/10},
            "annual_drift": (i - 4)/200,
            "daily_noise_volatility": (35 + i*3)/10000,
        }


def generate(seed, out):
    out.mkdir(parents=True, exist_ok=True)
    days = dates()
    assets = list(instruments())
    market = "SYN-MARKET"
    catalog = {
        "label": "Bundled synthetic sample data",
        "calendar": "The sample includes all weekdays and does not follow an exchange calendar.",
        "synthetic": True, "seed": seed, "start": days[0], "end": days[-1],
        "days": len(days), "instruments": assets, "market": market,
        "factors": list(FACTORS), "risk_free": "Daily simple rate in the RF column.",
        "method": (
            "All prices are fictional. Each weekday has independent normal factor shocks "
            "from a seeded polar transform. MKT is the market return above the daily "
            "risk-free rate. SIZE and VALUE are factor returns. Each instrument adds "
            "annual drift divided by 252, its three weighted factors and independent "
            "normal noise to the daily rate. Prices compound these simple returns. "
            "Rates and factors belong to the close at the end of each interval."
        ),
    }
    text = json.dumps(catalog, indent=2, sort_keys=True) + "\n"
    (out / "catalog.json").write_bytes(text.encode("utf-8"))
    with localcontext(Context(prec=34, rounding=ROUND_HALF_EVEN)), (
        out / "daily.csv"
    ).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["date", "RF", *FACTORS, market, *(a["symbol"] for a in assets)])
        shocks = normals(seed)
        prices = [Decimal(100)] * (1 + len(assets))
        for i, day in enumerate(days):
            rf = Decimal(200 + (i // 126) * 10) / (10000 * 252)
            factors = [Decimal("0.00025") + next(shocks)/100,
                       next(shocks)*Decimal("0.006"), next(shocks)*Decimal("0.007")]
            returns = [rf + factors[0]]
            for asset in assets:
                loading = asset["loadings"]
                exposure = sum(Decimal(str(loading[f])) * x for f, x in zip(FACTORS, factors))
                drift = Decimal(str(asset["annual_drift"])) / 252
                noise = Decimal(str(asset["daily_noise_volatility"])) * next(shocks)
                returns.append(rf + drift + exposure + noise)
            if i:
                prices = [p * (1 + r) for p, r in zip(prices, returns)]
            writer.writerow([day, *(f"{v:.12f}" for v in [rf, *factors]),
                             *(f"{p:.8f}" for p in prices)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "alphaswarm_quant/data")
    args = parser.parse_args()
    generate(args.seed, args.out)
