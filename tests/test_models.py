"""Tests for data models."""
import pytest
from datetime import datetime
from pcvalue.data_sources.models import PriceRow, Condition, FXRate, PartMatch


def test_price_row_creation():
    row = PriceRow(
        part_id="cpu_12600k",
        condition=Condition.NEW,
        price=379.99,
        currency="CAD",
        region="CA",
        source="csv_import",
        source_url="https://example.com",
        as_of=datetime(2025, 12, 15, 10, 0),
        confidence=0.95,
        raw_title="Intel Core i5-12600K",
        shipping_cost=15.0,
        tax_included=False,
    )
    assert row.part_id == "cpu_12600k"
    assert row.condition == Condition.NEW
    assert row.price == 379.99
    assert row.currency == "CAD"
    assert row.landed_cost() == 394.99


def test_price_row_to_dict():
    row = PriceRow(
        part_id="cpu_12600k",
        condition=Condition.NEW,
        price=379.99,
        currency="CAD",
        region="CA",
        source="csv_import",
        source_url="https://example.com",
        as_of=datetime(2025, 12, 15, 10, 0),
        confidence=0.95,
        raw_title="Intel Core i5-12600K",
    )
    d = row.to_dict()
    assert d["part_id"] == "cpu_12600k"
    assert d["condition"] == "new"
    assert d["price"] == 379.99
    assert d["currency"] == "CAD"
    assert d["as_of"] == "2025-12-15T10:00:00"


def test_price_row_from_dict():
    d = {
        "part_id": "cpu_12600k",
        "condition": "new",
        "price": 379.99,
        "currency": "CAD",
        "region": "CA",
        "shipping_cost": 15.0,
        "tax_included": False,
        "source": "csv_import",
        "source_url": "https://example.com",
        "as_of": "2025-12-15T10:00:00",
        "confidence": 0.95,
        "raw_title": "Intel Core i5-12600K",
        "raw_data": {},
    }
    row = PriceRow.from_dict(d)
    assert row.part_id == "cpu_12600k"
    assert row.condition == Condition.NEW
    assert row.price == 379.99
    assert row.shipping_cost == 15.0
    assert row.tax_included is False


def test_fx_rate_creation():
    rate = FXRate(
        date=datetime(2025, 12, 15),
        from_currency="USD",
        to_currency="CAD",
        rate=1.36,
        source_url="https://example.com",
        checked_date=datetime(2025, 12, 31),
    )
    assert rate.rate == 1.36
    assert rate.from_currency == "USD"
    assert rate.to_currency == "CAD"


def test_part_match():
    match = PartMatch(
        part_id="cpu_12600k",
        confidence=0.85,
        matched_fields={"manufacturer": "Intel", "model": "Core i5-12600K"},
        reason="Token overlap score: 0.85",
    )
    assert match.part_id == "cpu_12600k"
    assert match.confidence == 0.85

    no_match = PartMatch(part_id=None, confidence=0.0, reason="No match")
    assert no_match.part_id is None
    assert no_match.confidence == 0.0