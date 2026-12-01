"""Fetch day-ahead electricity prices from the ENTSO-E Transparency Platform."""

import argparse
import csv
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

API_URL = "https://web-api.tp.entsoe.eu/api"
API_TIME_FORMAT = "%Y%m%d%H%M"

# Bidding zone -> (EIC code, local timezone). Add more zones here.
ZONES = {
    "HR": ("10YHR-HEP------M", "Europe/Zagreb"),
    "SI": ("10YSI-ELES-----O", "Europe/Ljubljana"),
    "HU": ("10YHU-MAVIR----U", "Europe/Budapest"),
    "AT": ("10YAT-APG------L", "Europe/Vienna"),
    "DE_LU": ("10Y1001A1001A82H", "Europe/Berlin"),
}


class EntsoeError(Exception):
    pass


def _reason(root):
    return " ".join(t.text.strip() for t in root.iterfind(".//{*}Reason/{*}text") if t.text)


def query(api_key, **params):
    """GET the ENTSO-E API with the given parameters and return the parsed XML root."""
    url = f"{API_URL}?{urllib.parse.urlencode({'securityToken': api_key, **params})}"
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        # Errors come back as an Acknowledgement_MarketDocument explaining why.
        try:
            reason = _reason(ET.fromstring(e.read()))
        except ET.ParseError:
            reason = ""
        raise EntsoeError(reason or f"HTTP {e.code} {e.reason}") from None
    root = ET.fromstring(body)
    if root.tag.endswith("Acknowledgement_MarketDocument"):
        raise EntsoeError(_reason(root) or "request rejected")
    return root


def _resolution_minutes(resolution):
    if not (resolution.startswith("PT") and resolution.endswith("M")):
        raise ValueError(f"unsupported resolution {resolution!r}")
    return int(resolution[2:-1])


def parse_prices(root):
    """Return sorted [(utc_start, resolution_minutes, price), ...] from a price document."""
    rows = []
    for period in root.iterfind(".//{*}TimeSeries/{*}Period"):
        start = datetime.fromisoformat(period.findtext("{*}timeInterval/{*}start"))
        end = datetime.fromisoformat(period.findtext("{*}timeInterval/{*}end"))
        minutes = _resolution_minutes(period.findtext("{*}resolution"))
        step = timedelta(minutes=minutes)
        points = {
            int(p.findtext("{*}position")): float(p.findtext("{*}price.amount"))
            for p in period.iterfind("{*}Point")
        }
        price = None
        for pos in range(1, (end - start) // step + 1):
            # Curve type A03: an omitted position repeats the previous price.
            price = points.get(pos, price)
            if price is not None:
                rows.append((start + (pos - 1) * step, minutes, price))
    return sorted(rows)


def day_ahead_prices(api_key, zone, start, end=None):
    """Day-ahead prices for local delivery days start..end (inclusive).

    Returns [(local_start, resolution_minutes, EUR/MWh), ...].
    """
    # ponytail: one request, API caps it at 1 year; chunk the range if you need more.
    eic, tz_name = ZONES[zone]
    tz = ZoneInfo(tz_name)
    t0 = datetime.combine(start, time(), tz).astimezone(timezone.utc)
    t1 = datetime.combine((end or start) + timedelta(days=1), time(), tz).astimezone(timezone.utc)
    root = query(
        api_key,
        documentType="A44",
        **{"contract_MarketAgreement.type": "A01"},  # A01 = day-ahead auction
        in_Domain=eic,
        out_Domain=eic,
        periodStart=t0.strftime(API_TIME_FORMAT),
        periodEnd=t1.strftime(API_TIME_FORMAT),
    )
    return [(t.astimezone(tz), m, p) for t, m, p in parse_prices(root) if t0 <= t < t1]


def main():
    parser = argparse.ArgumentParser(description="Fetch ENTSO-E day-ahead prices as CSV.")
    parser.add_argument("--zone", default="HR", choices=ZONES)
    parser.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD, default today")
    parser.add_argument("--end", type=date.fromisoformat, help="YYYY-MM-DD, default --start")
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
        out.writerow([t.isoformat(), minutes, price])
