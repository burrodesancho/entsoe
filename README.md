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
