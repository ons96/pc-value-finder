"""Tests for price merging and precedence logic."""
import pytest
from datetime import datetime
from pcvalue.data_sources.models import PriceRow, Condition
from pcvalue.data_sources.merge import (
    merge_price_rows,
    convert_to_target_currency,
    deduplicate_by_part_region_currency,
    get_source_precedence,
    MergeConfig,
)
from pcvalue.data_sources.fx import FXRate


def make_row(
    part_id="cpu_12600k",
    condition=Condition.NEW,
    price=379.99,
    currency="CAD",
    region="CA",
    source="csv_import",
    source_type="manual",
    confidence=0.95,
):
    return PriceRow(
        part_id=part_id,
        condition=condition,
        price=price,
        currency=currency,
        region=region,
        source=source,
        source_url="https://example.com",
        as_of=datetime(2025, 12, 15, 10, 0),
        confidence=confidence,
        raw_title="Test Product",
        raw_data={"source_type": source_type},
    )


def test_get_source_precedence():
    assert get_source_precedence("csv_import", "manual") == 3
    assert get_source_precedence("ebay_browse", "api_verified") == 2
    assert get_source_precedence("unknown", "api_unverified") == 1
    assert get_source_precedence("unknown", "invalid") == 0


def test_merge_price_rows_precedence():
    """Manual source should win over API verified."""
    rows = [
        make_row(price=400.0, source="ebay_browse", source_type="api_verified"),
        make_row(price=380.0, source="csv_import", source_type="manual"),
    ]
    config = MergeConfig(target_currency="CAD", target_region="CA")
    merged = merge_price_rows(rows, config)

    assert len(merged) == 1
    assert merged[0].source == "csv_import"
    assert merged[0].price == 380.0


def test_merge_price_rows_same_precedence_lower_price_wins():
    """Within same precedence, lower price wins."""
    rows = [
        make_row(price=400.0, source="csv_import_a", source_type="manual"),
        make_row(price=380.0, source="csv_import_b", source_type="manual"),
    ]
    config = MergeConfig(target_currency="CAD", target_region="CA")
    merged = merge_price_rows(rows, config)

    assert len(merged) == 1
    assert merged[0].price == 380.0


def test_merge_price_rows_different_parts():
    """Different part_ids should not be merged together."""
    rows = [
        make_row(part_id="cpu_12600k", price=380.0),
        make_row(part_id="cpu_13600k", price=420.0),
    ]
    config = MergeConfig(target_currency="CAD", target_region="CA")
    merged = merge_price_rows(rows, config)

    assert len(merged) == 2


def test_merge_price_rows_different_currencies():
    """Different currencies should not be merged together."""
    rows = [
        make_row(price=380.0, currency="CAD"),
        make_row(price=280.0, currency="USD"),
    ]
    config = MergeConfig(target_currency="CAD", target_region="CA")
    merged = merge_price_rows(rows, config)

    assert len(merged) == 2


def test_convert_to_target_currency():
    rows = [
        make_row(price=280.0, currency="USD", region="US"),
    ]
    fx_rates = [
        FXRate(
            date=datetime(2025, 12, 15),
            from_currency="USD",
            to_currency="CAD",
            rate=1.36,
            source_url="https://example.com",
            checked_date=datetime(2025, 12, 31),
        )
    ]

    converted = convert_to_target_currency(rows, "CAD", "CA", fx_rates)

    assert len(converted) == 1
    assert converted[0].raw_data.get("converted_price") == pytest.approx(380.8, rel=0.01)
    assert converted[0].raw_data.get("converted_currency") == "CAD"


def test_convert_to_target_currency_same_currency():
    """No conversion needed if already in target currency."""
    rows = [make_row(price=380.0, currency="CAD")]
    fx_rates = []

    converted = convert_to_target_currency(rows, "CAD", "CA", fx_rates)

    assert len(converted) == 1
    assert "converted_price" not in converted[0].raw_data


def test_deduplicate_by_part_region_currency():
    rows = [
        make_row(price=380.0, confidence=0.9),
        make_row(price=370.0, confidence=0.95),
        make_row(price=390.0, confidence=0.8),
    ]
    deduped = deduplicate_by_part_region_currency(rows)

    assert len(deduped) == 1
    assert deduped[0].price == 370.0  # Lowest price wins
    assert deduped[0].confidence == 0.95


def test_deduplicate_different_currencies():
    rows = [
        make_row(price=380.0, currency="CAD"),
        make_row(price=280.0, currency="USD"),
    ]
    deduped = deduplicate_by_part_region_currency(rows)

    assert len(deduped) == 2