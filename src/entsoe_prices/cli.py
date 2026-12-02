"""Command-line interface: print day-ahead prices as CSV."""

import argparse
import csv
import os
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .client import ZONES, EntsoeError, day_ahead_prices


def _timezone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise argparse.ArgumentTypeError(f"unknown timezone {name!r}") from None


def main():
    parser = argparse.ArgumentParser(description="Fetch ENTSO-E day-ahead prices as CSV.")
    parser.add_argument("--zone", default="HR", choices=ZONES)
    parser.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD, default today")
    parser.add_argument("--end", type=date.fromisoformat, help="YYYY-MM-DD, default --start")
    parser.add_argument(
        "--tz", type=_timezone, default="UTC", help="output timezone, e.g. Europe/Zagreb (default UTC)"
    )
    args = parser.parse_args()

    api_key = os.environ.get("ENTSOE_API_KEY")
    if not api_key:
        sys.exit("error: ENTSOE_API_KEY is not set")
    start = args.start or datetime.now(ZoneInfo(ZONES[args.zone][1])).date()

    try:
        rows = day_ahead_prices(api_key, args.zone, start, args.end)
    except EntsoeError as e:
        sys.exit(f"error: {e}")

    out = csv.writer(sys.stdout)
    out.writerow(["start", "resolution_min", "price_eur_mwh"])
    for t, minutes, price in rows:
        out.writerow([t.astimezone(args.tz).isoformat(), minutes, price])
