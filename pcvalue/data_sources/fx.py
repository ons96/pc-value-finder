"""FX rate loading and conversion."""
import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import FXRate


DEFAULT_FX_PATH = Path("data/regional/fx_rates.csv")


def load_fx_rates(csv_path: Path = DEFAULT_FX_PATH) -> list[FXRate]:
    """Load FX rates from CSV."""
    rates = []
    if not csv_path.exists():
        return rates
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                rates.append(FXRate.from_dict(row))
            except Exception:
                pass
    return rates


def get_fx_rate(
    from_currency: str,
    to_currency: str,
    on_date: datetime,
    rates: list[FXRate],
) -> Optional[float]:
    """Get the best available FX rate for a date."""
    from_currency = from_currency.upper()
    to_currency = to_currency.upper()

    if from_currency == to_currency:
        return 1.0

    # Find rate with date <= on_date, closest to on_date
    candidates = [
        r for r in rates
        if r.from_currency == from_currency
        and r.to_currency == to_currency
        and r.date <= on_date
    ]
    if not candidates:
        # Try inverse
        candidates = [
            r for r in rates
            if r.from_currency == to_currency
            and r.to_currency == from_currency
            and r.date <= on_date
        ]
        if candidates:
            best = max(candidates, key=lambda r: r.date)
            return 1.0 / best.rate
        return None

    best = max(candidates, key=lambda r: r.date)
    return best.rate


def convert_price(
    price: float,
    from_currency: str,
    to_currency: str,
    on_date: datetime,
    rates: list[FXRate],
) -> Optional[float]:
    """Convert price using FX rate."""
    rate = get_fx_rate(from_currency, to_currency, on_date, rates)
    if rate is None:
        return None
    return price * rate