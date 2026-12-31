"""Tests for FX rate loading and conversion."""
import pytest
from datetime import datetime
from pathlib import Path

from pcvalue.data_sources.fx import load_fx_rates, get_fx_rate, convert_price
from pcvalue.data_sources.models import FXRate


def test_load_fx_rates(tmp_path):
    csv_file = tmp_path / "fx_rates.csv"
    csv_file.write_text("""date,from_currency,to_currency,rate,source_url,checked_date
2025-12-15,USD,CAD,1.36,https://example.com,2025-12-31
2025-12-31,USD,CAD,1.37,https://example.com,2025-12-31
""")

    rates = load_fx_rates(csv_file)
    assert len(rates) == 2
    assert rates[0].rate == 1.36
    assert rates[1].rate == 1.37
    assert rates[0].from_currency == "USD"
    assert rates[0].to_currency == "CAD"


def test_load_fx_rates_missing_file(tmp_path):
    rates = load_fx_rates(tmp_path / "nonexistent.csv")
    assert rates == []


def test_get_fx_rate_direct():
    rates = [
        FXRate(
            date=datetime(2025, 12, 15),
            from_currency="USD",
            to_currency="CAD",
            rate=1.36,
            source_url="https://example.com",
            checked_date=datetime(2025, 12, 31),
        ),
        FXRate(
            date=datetime(2025, 12, 31),
            from_currency="USD",
            to_currency="CAD",
            rate=1.37,
            source_url="https://example.com",
            checked_date=datetime(2025, 12, 31),
        ),
    ]

    # Request rate for Dec 20 - should get Dec 15 rate
    rate = get_fx_rate("USD", "CAD", datetime(2025, 12, 20), rates)
    assert rate == 1.36

    # Request rate for Dec 31 - should get Dec 31 rate
    rate = get_fx_rate("USD", "CAD", datetime(2025, 12, 31), rates)
    assert rate == 1.37

    # Request rate before earliest - should return None
    rate = get_fx_rate("USD", "CAD", datetime(2025, 12, 1), rates)
    assert rate is None


def test_get_fx_rate_inverse():
    rates = [
        FXRate(
            date=datetime(2025, 12, 15),
            from_currency="USD",
            to_currency="CAD",
            rate=1.36,
            source_url="https://example.com",
            checked_date=datetime(2025, 12, 31),
        ),
    ]

    # Request CAD->USD (inverse)
    rate = get_fx_rate("CAD", "USD", datetime(2025, 12, 20), rates)
    assert rate == pytest.approx(1 / 1.36, rel=0.001)


def test_get_fx_rate_same_currency():
    rates = []
    rate = get_fx_rate("CAD", "CAD", datetime(2025, 12, 20), rates)
    assert rate == 1.0


def test_convert_price():
    rates = [
        FXRate(
            date=datetime(2025, 12, 15),
            from_currency="USD",
            to_currency="CAD",
            rate=1.36,
            source_url="https://example.com",
            checked_date=datetime(2025, 12, 31),
        ),
    ]

    converted = convert_price(280.0, "USD", "CAD", datetime(2025, 12, 20), rates)
    assert converted == pytest.approx(380.8, rel=0.01)

    # No rate available
    converted = convert_price(100.0, "EUR", "CAD", datetime(2025, 12, 20), rates)
    assert converted is None