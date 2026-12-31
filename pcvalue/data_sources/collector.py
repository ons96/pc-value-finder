"""Main price collection orchestrator."""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .adapter import registry, CollectionResult
from .csv_import import CSVImportAdapter
from .ebay_browse import EbayBrowseAdapter
from .models import PriceRow
from .merge import merge_price_rows, convert_to_target_currency, deduplicate_by_part_region_currency, generate_coverage_report, MergeConfig
from .fx import load_fx_rates, DEFAULT_FX_PATH
from .matcher import load_part_catalog


def setup_adapters(
    csv_path: Optional[str] = None,
    part_catalog_path: Optional[str] = None,
    ebay_client_id: Optional[str] = None,
    ebay_client_secret: Optional[str] = None,
    ebay_region: str = "US",
    ebay_currency: str = "USD",
) -> None:
    """Register all available adapters."""
    if csv_path:
        registry.register(CSVImportAdapter(csv_path, part_catalog_path))

    if ebay_client_id and ebay_client_secret:
        registry.register(EbayBrowseAdapter(
            client_id=ebay_client_id,
            client_secret=ebay_client_secret,
            region=ebay_region,
            currency=ebay_currency,
            part_catalog_path=part_catalog_path,
        ))


def collect_prices(
    part_ids: Optional[list[str]] = None,
    target_currency: str = "CAD",
    target_region: str = "CA",
    fx_rates_path: Optional[Path] = None,
) -> tuple[list[PriceRow], dict]:
    """Run collection on all adapters, merge, convert, and dedupe."""
    fx_rates = load_fx_rates(fx_rates_path or DEFAULT_FX_PATH)

    results = registry.collect_all(part_ids)

    # Flatten all rows
    all_rows = []
    for result in results:
        all_rows.extend(result.rows)

    # Merge by precedence
    config = MergeConfig(target_currency=target_currency, target_region=target_region, fx_rates=fx_rates)
    merged = merge_price_rows(all_rows, config)

    # Convert to target currency
    converted = convert_to_target_currency(merged, target_currency, target_region, fx_rates)

    # Final dedupe
    final = deduplicate_by_part_region_currency(converted, prefer_currency=target_currency)

    # Coverage report
    coverage = generate_coverage_report(results)

    return final, coverage


def write_price_snapshot(rows: list[PriceRow], output_dir: Path) -> Path:
    """Write price rows to dated CSV snapshot."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"prices_{timestamp}.csv"

    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        if not rows:
            f.write("part_id,condition,price,currency,region,shipping_cost,tax_included,source,source_url,as_of,confidence,raw_title\n")
            return output_path

        fieldnames = [
            "part_id", "condition", "price", "currency", "region",
            "shipping_cost", "tax_included", "source", "source_url",
            "as_of", "confidence", "raw_title",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "part_id": row.part_id,
                "condition": row.condition.value,
                "price": row.price,
                "currency": row.currency,
                "region": row.region,
                "shipping_cost": row.shipping_cost if row.shipping_cost is not None else "",
                "tax_included": row.tax_included,
                "source": row.source,
                "source_url": row.source_url,
                "as_of": row.as_of.isoformat(),
                "confidence": row.confidence,
                "raw_title": row.raw_title,
            })

    return output_path


def write_coverage_report(coverage: dict, output_dir: Path) -> Path:
    """Write coverage report to JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"coverage_{timestamp}.json"

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(coverage, f, indent=2, default=str)

    return output_path


import csv