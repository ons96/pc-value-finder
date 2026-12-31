"""Price row merging, deduplication, and precedence logic."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from .models import PriceRow, PriceSourceType
from .fx import convert_price


@dataclass
class MergeConfig:
    """Configuration for price merging."""
    target_currency: str = "CAD"
    target_region: str = "CA"
    fx_rates: list = None


SOURCE_PRECEDENCE = {
    PriceSourceType.MANUAL: 3,
    PriceSourceType.API_VERIFIED: 2,
    PriceSourceType.API_UNVERIFIED: 1,
}


def get_source_precedence(source_name: str, source_type: str) -> int:
    """Get precedence value for a source (higher wins)."""
    try:
        return SOURCE_PRECEDENCE[PriceSourceType(source_type)]
    except ValueError:
        return 0


def merge_price_rows(
    rows: list[PriceRow],
    config: MergeConfig,
) -> list[PriceRow]:
    """
    Merge price rows by (part_id, condition, currency, region).
    Precedence: manual > api_verified > api_unverified.
    Within same precedence: lowest price wins.
    """
    # Group by key
    groups = defaultdict(list)
    for row in rows:
        key = (row.part_id, row.condition, row.currency, row.region)
        groups[key].append(row)

    merged = []
    for key, group in groups.items():
        # Sort by precedence desc, then price asc, then confidence desc
        group.sort(key=lambda r: (
            -get_source_precedence(r.source, r.raw_data.get("source_type", "api_unverified")),
            r.price,
            -r.confidence,
        ))
        best = group[0]
        merged.append(best)

    return merged


def convert_to_target_currency(
    rows: list[PriceRow],
    target_currency: str,
    target_region: str,
    fx_rates: list,
) -> list[PriceRow]:
    """Convert all prices to target currency, keeping original."""
    converted = []
    for row in rows:
        new_row = PriceRow(
            part_id=row.part_id,
            condition=row.condition,
            price=row.price,
            currency=row.currency,
            region=row.region,
            source=row.source,
            source_url=row.source_url,
            as_of=row.as_of,
            confidence=row.confidence,
            raw_title=row.raw_title,
            shipping_cost=row.shipping_cost,
            tax_included=row.tax_included,
            raw_data=row.raw_data.copy(),
        )

        if row.currency != target_currency:
            converted_price = convert_price(
                row.price, row.currency, target_currency, row.as_of, fx_rates
            )
            converted_shipping = None
            if row.shipping_cost is not None:
                converted_shipping = convert_price(
                    row.shipping_cost, row.currency, target_currency, row.as_of, fx_rates
                )

            if converted_price is not None:
                new_row.raw_data["converted_price"] = converted_price
                new_row.raw_data["converted_currency"] = target_currency
                if converted_shipping is not None:
                    new_row.raw_data["converted_shipping_cost"] = converted_shipping

        converted.append(new_row)

    return converted


def deduplicate_by_part_region_currency(
    rows: list[PriceRow],
    prefer_currency: str = "CAD",
) -> list[PriceRow]:
    """
    Final dedupe: one row per part_id per region per currency.
    Keeps the lowest price with highest confidence.
    """
    groups = defaultdict(list)
    for row in rows:
        key = (row.part_id, row.condition, row.region, row.currency)
        groups[key].append(row)

    result = []
    for key, group in groups.items():
        group.sort(key=lambda r: (r.price, -r.confidence))
        result.append(group[0])

    return result


def generate_coverage_report(results: list) -> dict:
    """Generate coverage report from collection results."""
    from .adapter import CollectionResult

    report = {
        "sources": {},
        "total_rows": 0,
        "by_currency": {},
        "by_region": {},
        "by_condition": {},
    }

    for result in results:
        if not isinstance(result, CollectionResult):
            continue

        source_report = {
            "rows_collected": len(result.rows),
            "errors": len(result.errors),
            "rate_limited": result.rate_limited,
            "currencies": {},
            "regions": {},
            "conditions": {},
        }

        for row in result.rows:
            source_report["currencies"][row.currency] = source_report["currencies"].get(row.currency, 0) + 1
            source_report["regions"][row.region] = source_report["regions"].get(row.region, 0) + 1
            source_report["conditions"][row.condition.value] = source_report["conditions"].get(row.condition.value, 0) + 1

            report["by_currency"][row.currency] = report["by_currency"].get(row.currency, 0) + 1
            report["by_region"][row.region] = report["by_region"].get(row.region, 0) + 1
            report["by_condition"][row.condition.value] = report["by_condition"].get(row.condition.value, 0) + 1

        report["sources"][result.source_name] = source_report
        report["total_rows"] += len(result.rows)

    return report