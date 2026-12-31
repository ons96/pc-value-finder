"""Tests for CSV import adapter."""
import pytest
from datetime import datetime
from pathlib import Path

from pcvalue.data_sources.csv_import import CSVImportAdapter
from pcvalue.data_sources.models import PriceRow, Condition
from pcvalue.data_sources.adapter import CollectionResult


def test_csv_import_adapter_basic(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title,shipping_cost,tax_included
cpu_12600k,new,379.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-12600K,15.00,false
gpu_4070,new,749.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070,20.00,false
""")

    adapter = CSVImportAdapter(str(csv_file))
    assert adapter.is_available()

    result = adapter.collect()
    assert isinstance(result, CollectionResult)
    assert len(result.rows) == 2
    assert result.errors == []

    row1 = result.rows[0]
    assert row1.part_id == "cpu_12600k"
    assert row1.condition == Condition.NEW
    assert row1.price == 379.99
    assert row1.currency == "CAD"
    assert row1.region == "CA"
    assert row1.shipping_cost == 15.0
    assert row1.tax_included is False
    assert row1.source == "csv_import"
    assert row1.confidence == 0.95
    assert row1.landed_cost() == 394.99


def test_csv_import_adapter_missing_file(tmp_path):
    adapter = CSVImportAdapter(str(tmp_path / "nonexistent.csv"))
    assert not adapter.is_available()

    result = adapter.collect()
    assert len(result.rows) == 0
    assert len(result.errors) == 1
    assert "not found" in result.errors[0]


def test_csv_import_adapter_with_matching(tmp_path):
    # Catalog with part specs
    catalog_file = tmp_path / "catalog.csv"
    catalog_file.write_text("""part_id,category,manufacturer,model,aliases
cpu_12600k,cpu,Intel,Core i5-12600K,"i5-12600K;i5 12600K"
""")

    # CSV without part_id, with title that can be matched
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title,shipping_cost,tax_included
,new,379.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-12600K Processor,15.00,false
""")

    adapter = CSVImportAdapter(str(csv_file), part_catalog_path=str(catalog_file))
    result = adapter.collect()

    assert len(result.rows) == 1
    assert result.rows[0].part_id == "cpu_12600k"


def test_csv_import_adapter_part_filter(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title
cpu_12600k,new,379.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-12600K
cpu_13600k,new,429.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-13600K
gpu_4070,new,749.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070
""")

    adapter = CSVImportAdapter(str(csv_file))
    result = adapter.collect(part_ids=["cpu_12600k", "cpu_13600k"])

    assert len(result.rows) == 2
    part_ids = {r.part_id for r in result.rows}
    assert part_ids == {"cpu_12600k", "cpu_13600k"}


def test_csv_import_adapter_invalid_row(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title
cpu_12600k,new,379.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Intel Core i5-12600K
invalid_row,new,not_a_number,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,Invalid
gpu_4070,new,749.99,CAD,CA,https://example.com,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070
""")

    adapter = CSVImportAdapter(str(csv_file))
    result = adapter.collect()

    assert len(result.rows) == 2
    assert len(result.errors) == 1
    assert "Row 2" in result.errors[0]