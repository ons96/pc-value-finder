"""Configuration defaults for pc-value-finder."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

DEFAULT_REGION = "toronto"
DEFAULT_CURRENCY = "CAD"
DEFAULT_OWNERSHIP_YEARS = 5.0
DEFAULT_LOAD_HOURS_WEEK = 10.0
DEFAULT_IDLE_HOURS_WEEK = 20.0
DEFAULT_FX_RATE = 1.35
DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_OUT_DIR = Path(__file__).parent.parent / "out"


@dataclass
class Config:
    region: str = DEFAULT_REGION
    currency: str = DEFAULT_CURRENCY
    ownership_years: float = DEFAULT_OWNERSHIP_YEARS
    load_hours_week: float = DEFAULT_LOAD_HOURS_WEEK
    idle_hours_week: float = DEFAULT_IDLE_HOURS_WEEK
    fx_rate: float = DEFAULT_FX_RATE
    data_dir: Path = DEFAULT_DATA_DIR
    out_dir: Path = DEFAULT_OUT_DIR
    electricity_price_override: Optional[float] = None
    tax_rate_override: Optional[float] = None
