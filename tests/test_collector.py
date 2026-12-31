"""Tests for the collector orchestration."""
import pytest
from datetime import datetime
from pathlib import Path

from pcvalue.data_sources.collector import (
    setup_adapters,
    collect_prices,
    write_price_snapshot,
    write_coverage_report,
)
from pcvalue.data_sources.csv_import import CSVImportAdapter
from pcvalue.data_sources.adapter import registry
from pcvalue.data_sources.models import PriceRow, Condition


def test_setup_adapters_csv_only(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title
cpu_12600k,new,379.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-12600K
""")
    catalog_file = tmp_path / "catalog.csv"
    catalog_file.write_text("""part_id,category,manufacturer,model
cpu_12600k,cpu,Intel,Core i5-12600K
""")

    # Clear registry first
    registry._adapters.clear()

    setup_adapters(csv_path=str(csv_file), part_catalog_path=str(catalog_file))

    adapters = registry.all()
    assert len(adapters) == 1
    assert adapters[0].source_name == "csv_import"
    assert registry.get("csv_import") is not None
    assert registry.get("ebay_browse") is None


def test_collect_prices_integration(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title,shipping_cost,tax_included
cpu_12600k,new,379.99,CAD,CA,https://example.com/ca,2025-12-15T10:00:00,0.95,Intel Core i5-12600K,15.00,false
cpu_12600k,new,289.99,USD,US,https://example.com/us,2025-12-15T10:00:00,0.95,Intel Core i5-12600K,10.00,false
gpu_4070,new,749.99,CAD,CA,https://example.com/ca,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070,20.00,false
""")
    catalog_file = tmp_path / "catalog.csv"
    catalog_file.write_text("""part_id,category,manufacturer,model,aliases
cpu_12600k,cpu,Intel,Core i5-12600K,"i5-12600K;i5 12600K"
gpu_4070,gpu,NVIDIA,GeForce RTX 4070,"RTX 4070;4070"
""")
    fx_file = tmp_path / "fx_rates.csv"
    fx_file.write_text("""date,from_currency,to_currency,rate,source_url,checked_date
2025-12-15,USD,CAD,1.36,https://example.com,2025-12-31
""")

    registry._adapters.clear()
    setup_adapters(csv_path=str(csv_file), part_catalog_path=str(catalog_file))

    rows, coverage = collect_prices(
        target_currency="CAD",
        target_region="CA",
        fx_rates_path=fx_file,
    )

    # Expect 3 rows: cpu_12600k CAD/CA, cpu_12600k USD/US, gpu_4070 CAD/CA
    # (different region/currency combos are kept separate)
    assert len(rows) == 3
    part_ids = {r.part_id for r in rows}
    assert part_ids == {"cpu_12600k", "gpu_4070"}

    # Check CAD conversion for USD row (cpu_12600k USD/US)
    cpu_usd_row = next(r for r in rows if r.part_id == "cpu_12600k" and r.currency == "USD")
    assert "converted_price" in cpu_usd_row.raw_data
    assert cpu_usd_row.raw_data["converted_price"] == pytest.approx(289.99 * 1.36, rel=0.01)

    # Coverage report
    assert coverage["total_rows"] == 3  # 3 raw rows collected
    assert "csv_import" in coverage["sources"]
    assert coverage["sources"]["csv_import"]["rows_collected"] == 3


def test_write_price_snapshot(tmp_path):
    rows = [
        PriceRow(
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
    ]

    output_dir = tmp_path / "snapshots"
    path = write_price_snapshot(rows, output_dir)

    assert path.exists()
    content = path.read_text()
    assert "cpu_12600k" in content
    assert "379.99" in content
    assert "CAD" in content
    assert "15.0" in content


def test_write_price_snapshot_empty(tmp_path):
    output_dir = tmp_path / "snapshots"
    path = write_price_snapshot([], output_dir)

    assert path.exists()
    content = path.read_text()
    assert "part_id" in content  # Header only


def test_write_coverage_report(tmp_path):
    from pcvalue.data_sources.adapter import CollectionResult

    coverage = {
        "sources": {
            "csv_import": {
                "rows_collected": 5,
                "errors": 0,
                "rate_limited": False,
                "currencies": {"CAD": 3, "USD": 2},
                "regions": {"CA": 3, "US": 2},
                "conditions": {"new": 5},
            }
        },
        "total_rows": 5,
        "by_currency": {"CAD": 3, "USD": 2},
        "by_region": {"CA": 3, "US": 2},
        "by_condition": {"new": 5},
    }

    output_dir = tmp_path / "coverage"
    path = write_coverage_report(coverage, output_dir)

    assert path.exists()
    import json
    with open(path) as f:
        loaded = json.load(f)
    assert loaded["total_rows"] == 5
    assert loaded["sources"]["csv_import"]["rows_collected"] == 5