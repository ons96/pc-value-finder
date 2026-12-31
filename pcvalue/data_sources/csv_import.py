"""CSV import adapter for manual price data."""
import csv
from datetime import datetime
from typing import Optional
from pathlib import Path

from .adapter import PriceAdapter, CollectionResult
from .models import PriceRow, Condition, PartMatch
from .matcher import load_part_catalog, match_title_to_part


class CSVImportAdapter(PriceAdapter):
    """Adapter for importing prices from CSV files."""

    source_name = "csv_import"
    source_type = "manual"

    def __init__(
        self,
        csv_path: str,
        part_catalog_path: Optional[str] = None,
        rate_limit_delay: float = 0.0,
        max_retries: int = 0,
    ):
        super().__init__(rate_limit_delay, max_retries)
        self.csv_path = Path(csv_path)
        self.part_catalog_path = part_catalog_path
        self._part_catalog: dict = {}
        if part_catalog_path:
            self._part_catalog = load_part_catalog(part_catalog_path)

    def is_available(self) -> bool:
        return self.csv_path.exists()

    def collect(self, part_ids: Optional[list[str]] = None) -> CollectionResult:
        rows = []
        errors = []
        part_filter = set(part_ids) if part_ids else None

        if not self.csv_path.exists():
            return CollectionResult(
                rows=[],
                errors=[f"CSV file not found: {self.csv_path}"],
                source_name=self.source_name,
                collected_at=datetime.now(),
            )

        try:
            with open(self.csv_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    try:
                        price_row = self._parse_row(row, i + 1)
                        if price_row is None:
                            continue
                        if part_filter and price_row.part_id not in part_filter:
                            continue
                        rows.append(price_row)
                    except Exception as e:
                        errors.append(f"Row {i + 1}: {e}")
        except Exception as e:
            errors.append(f"Failed to read CSV: {e}")

        return CollectionResult(
            rows=rows,
            errors=errors,
            source_name=self.source_name,
            collected_at=datetime.now(),
        )

    def _parse_row(self, row: dict, row_num: int) -> Optional[PriceRow]:
        """Parse a CSV row into a PriceRow."""
        required = ['condition', 'price', 'currency', 'region', 'source_url', 'as_of', 'confidence', 'raw_title']
        for field in required:
            if field not in row or not row[field]:
                raise ValueError(f"Missing required field: {field}")

        part_id = row.get('part_id', '').strip()
        if not part_id and self._part_catalog:
            match = match_title_to_part(row['raw_title'], self._part_catalog)
            if match.part_id:
                part_id = match.part_id
            else:
                raise ValueError(f"Could not match title to part_id: {row['raw_title']}")

        if not part_id:
            raise ValueError("No part_id and no catalog for matching")

        condition = Condition(row['condition'].strip().lower())
        if condition not in Condition:
            raise ValueError(f"Invalid condition: {condition}")

        price = float(row['price'])
        currency = row['currency'].strip().upper()
        region = row['region'].strip().upper()
        source_url = row['source_url'].strip()
        as_of = datetime.fromisoformat(row['as_of'].strip())
        confidence = float(row['confidence'])
        raw_title = row['raw_title'].strip()

        shipping_cost = None
        if row.get('shipping_cost') and row['shipping_cost'].strip():
            shipping_cost = float(row['shipping_cost'])

        tax_included = row.get('tax_included', '').strip().lower() in ('true', '1', 'yes')

        raw_data = {k: v for k, v in row.items() if k not in (
            'part_id', 'condition', 'price', 'currency', 'region',
            'source_url', 'as_of', 'confidence', 'raw_title',
            'shipping_cost', 'tax_included'
        )}

        return PriceRow(
            part_id=part_id,
            condition=condition,
            price=price,
            currency=currency,
            region=region,
            source=self.source_name,
            source_url=source_url,
            as_of=as_of,
            confidence=confidence,
            raw_title=raw_title,
            shipping_cost=shipping_cost,
            tax_included=tax_included,
            raw_data=raw_data,
        )