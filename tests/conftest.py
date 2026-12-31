"""Pytest configuration and fixtures."""
import pytest
import sys
from pathlib import Path

# Add workspace to path
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture
def sample_catalog(tmp_path):
    catalog_file = tmp_path / "catalog.csv"
    catalog_file.write_text("""part_id,category,manufacturer,model,aliases
cpu_12600k,cpu,Intel,Core i5-12600K,"i5-12600K;i5 12600K"
cpu_13600k,cpu,Intel,Core i5-13600K,"i5-13600K;i5 13600K"
gpu_4070,gpu,NVIDIA,GeForce RTX 4070,"RTX 4070;4070"
gpu_4070ti,gpu,NVIDIA,GeForce RTX 4070 Ti,"RTX 4070 Ti;4070 Ti"
""")
    return catalog_file


@pytest.fixture
def sample_prices_csv(tmp_path):
    csv_file = tmp_path / "prices.csv"
    csv_file.write_text("""part_id,condition,price,currency,region,source_url,as_of,confidence,raw_title,shipping_cost,tax_included
cpu_12600k,new,379.99,CAD,CA,https://example.com/ca,2025-12-15T10:00:00,0.95,Intel Core i5-12600K,15.00,false
cpu_12600k,new,289.99,USD,US,https://example.com/us,2025-12-15T10:00:00,0.95,Intel Core i5-12600K,10.00,false
gpu_4070,new,749.99,CAD,CA,https://example.com/ca,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070,20.00,false
gpu_4070,new,549.99,USD,US,https://example.com/us,2025-12-15T10:00:00,0.95,NVIDIA RTX 4070,15.00,false
""")
    return csv_file


@pytest.fixture
def sample_fx_rates_csv(tmp_path):
    fx_file = tmp_path / "fx_rates.csv"
    fx_file.write_text("""date,from_currency,to_currency,rate,source_url,checked_date
2025-12-15,USD,CAD,1.36,https://example.com,2025-12-31
""")
    return fx_file