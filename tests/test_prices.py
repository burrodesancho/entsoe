import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

import entsoe_prices

DOC = """<?xml version="1.0" encoding="UTF-8"?>
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3">
  <TimeSeries>
    <curveType>A03</curveType>
    <Period>
      <timeInterval><start>2026-11-30T23:00Z</start><end>2026-12-01T00:00Z</end></timeInterval>
      <resolution>PT15M</resolution>
      <Point><position>1</position><price.amount>10.5</price.amount></Point>
      <Point><position>2</position><price.amount>20</price.amount></Point>
      <Point><position>4</position><price.amount>-1.25</price.amount></Point>
    </Period>
  </TimeSeries>
</Publication_MarketDocument>"""


def test_parse_fills_a03_gaps():
    rows = entsoe_prices.parse_prices(ET.fromstring(DOC))
    utc = lambda h, m: datetime(2026, 11, 30, h, m, tzinfo=timezone.utc)
    assert rows == [
        (utc(23, 0), 15, 10.5),
        (utc(23, 15), 15, 20.0),
        (utc(23, 30), 15, 20.0),  # omitted position repeats previous price
        (utc(23, 45), 15, -1.25),
    ]


def test_day_ahead_uses_local_day_bounds(monkeypatch):
    sent = {}

    def fake_query(_api_key, **params):
        sent.update(params)
        return ET.fromstring(DOC)

    monkeypatch.setattr(entsoe_prices, "query", fake_query)
    rows = entsoe_prices.day_ahead_prices("key", "HR", date(2026, 12, 1))

    # Zagreb is UTC+1 in winter: local 2026-12-01 = 2026-11-30 23:00Z .. 2026-12-01 23:00Z
    assert sent["periodStart"] == "202611302300"
    assert sent["periodEnd"] == "202612012300"
    assert sent["in_Domain"] == sent["out_Domain"] == "10YHR-HEP------M"
    assert rows[0][0].isoformat() == "2026-12-01T00:00:00+01:00"
