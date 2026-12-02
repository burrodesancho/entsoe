# entsoe-prices

Day-ahead electricity prices from the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/) as CSV.

Put your key in `.env` (`ENTSOE_API_KEY=...`), then:

```bash
uv run --env-file .env entsoe-prices                       # HR, today
uv run --env-file .env entsoe-prices --start 2026-12-02    # one day
uv run --env-file .env entsoe-prices --zone SI --start 2026-11-01 --end 2026-11-30
uv run --env-file .env entsoe-prices --tz Europe/Zagreb   # local time instead of UTC
```

`--start`/`--end` are delivery days in the zone's local time; output timestamps are UTC unless `--tz` is given.

From Python:

```python
from datetime import date
from entsoe_prices import day_ahead_prices

rows = day_ahead_prices(api_key, "HR", date(2026, 12, 1))  # [(utc_start, resolution_min, EUR/MWh), ...]
```

Add bidding zones to `ZONES` in `src/entsoe_prices/client.py` (EIC code + timezone).
Other ENTSO-E document types can reuse `query(api_key, **params)`.

Tests: `uv run pytest`

## How it works

The package has one data module and one command-line module, and uses only the Python standard library.

| File | Purpose |
|---|---|
| `src/entsoe_prices/client.py` | API access and parsing: `ZONES`, `query()`, `parse_prices()`, `day_ahead_prices()` |
| `src/entsoe_prices/cli.py` | The `entsoe-prices` command: reads arguments, prints CSV |
| `src/entsoe_prices/__init__.py` | Re-exports the public API |

**Flow:** `day_ahead_prices(api_key, zone, start, end)` converts the requested local delivery days to a UTC window and calls `query()`. That sends a request to `https://web-api.tp.entsoe.eu/api` with `documentType=A44` and `contract_MarketAgreement.type=A01` (day-ahead auction). `parse_prices()` turns the XML response into `(utc_start, resolution_min, EUR/MWh)` rows.

**Behaviour:**
- `--start`/`--end` select whole delivery days in the zone's local time (dates inclusive). Output timestamps are UTC unless `--tz` is given.
- Prices are per 15 minutes: 96 rows a day, 100 when the clocks go back, 92 when they go forward.
- Missing positions in the response (curve type A03) take the previous price.
- API errors (e.g. no data yet) are reported as `EntsoeError`; the CLI prints the reason and exits with status 1.
- One request covers at most one year.
- Day-ahead prices are published once a day, around 13:00 CET, for the next day.

**Adding a zone:** add `"XX": ("<EIC code>", "<IANA timezone>")` to `ZONES` in `client.py`.

**Other ENTSO-E data:** `query(api_key, **params)` works for any document type and returns the parsed XML.
