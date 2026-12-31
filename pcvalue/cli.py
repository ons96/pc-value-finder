"""Command-line interface for pc-value-finder."""
import argparse
import os
import sys
from pathlib import Path

from .data_sources.collector import (
    setup_adapters,
    collect_prices,
    write_price_snapshot,
    write_coverage_report,
)
from .data_sources.adapter import registry


def main():
    parser = argparse.ArgumentParser(description="PC Value Finder - Price Collection")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # collect command
    collect_parser = subparsers.add_parser("collect", help="Collect prices from configured sources")
    collect_parser.add_argument("--csv", help="Path to CSV import file")
    collect_parser.add_argument("--catalog", help="Path to part catalog CSV for title matching")
    collect_parser.add_argument("--part-ids", nargs="+", help="Specific part IDs to collect")
    collect_parser.add_argument("--target-currency", default="CAD", help="Target currency for conversion")
    collect_parser.add_argument("--target-region", default="CA", help="Target region")
    collect_parser.add_argument("--fx-rates", help="Path to FX rates CSV")
    collect_parser.add_argument("--output-dir", default="data/snapshots", help="Output directory for snapshots")
    collect_parser.add_argument("--ebay-region", default="US", help="eBay marketplace region")
    collect_parser.add_argument("--ebay-currency", default="USD", help="eBay marketplace currency")

    args = parser.parse_args()

    if args.command == "collect":
        # Get eBay credentials from env
        ebay_client_id = os.environ.get("EBAY_CLIENT_ID")
        ebay_client_secret = os.environ.get("EBAY_CLIENT_SECRET")

        setup_adapters(
            csv_path=args.csv,
            part_catalog_path=args.catalog,
            ebay_client_id=ebay_client_id,
            ebay_client_secret=ebay_client_secret,
            ebay_region=args.ebay_region,
            ebay_currency=args.ebay_currency,
        )

        print(f"Registered adapters: {[a.source_name for a in registry.all()]}")
        print(f"Available adapters: {[a.source_name for a in registry.available()]}")

        rows, coverage = collect_prices(
            part_ids=args.part_ids,
            target_currency=args.target_currency,
            target_region=args.target_region,
            fx_rates_path=Path(args.fx_rates) if args.fx_rates else None,
        )

        output_dir = Path(args.output_dir)
        snapshot_path = write_price_snapshot(rows, output_dir)
        coverage_path = write_coverage_report(coverage, output_dir)

        print(f"\nCollected {len(rows)} price rows")
        print(f"Snapshot written to: {snapshot_path}")
        print(f"Coverage report written to: {coverage_path}")
        print(f"\nCoverage summary:")
        print(f"  Total rows: {coverage['total_rows']}")
        print(f"  By source: { {k: v['rows_collected'] for k, v in coverage['sources'].items()} }")
        print(f"  By currency: {coverage['by_currency']}")
        print(f"  By region: {coverage['by_region']}")

        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())