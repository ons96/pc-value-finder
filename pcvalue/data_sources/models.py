"""Core data models for price collection."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class Condition(str, Enum):
    NEW = "new"
    USED = "used"
    OPEN_BOX = "open-box"
    REFURB = "refurb"


class PriceSourceType(str, Enum):
    MANUAL = "manual"
    API_VERIFIED = "api_verified"
    API_UNVERIFIED = "api_unverified"


@dataclass
class PriceRow:
    """A single price observation for a part."""
    part_id: str
    condition: Condition
    price: float
    currency: str
    region: str
    source: str
    source_url: str
    as_of: datetime
    confidence: float
    raw_title: str
    shipping_cost: Optional[float] = None
    tax_included: bool = False
    raw_data: dict = field(default_factory=dict)

    def landed_cost(self) -> float:
        """Return item price + shipping (excludes tax, caller adds tax separately)."""
        return self.price + (self.shipping_cost or 0.0)

    def to_dict(self) -> dict:
        return {
            "part_id": self.part_id,
            "condition": self.condition.value,
            "price": self.price,
            "currency": self.currency,
            "region": self.region,
            "shipping_cost": self.shipping_cost,
            "tax_included": self.tax_included,
            "source": self.source,
            "source_url": self.source_url,
            "as_of": self.as_of.isoformat(),
            "confidence": self.confidence,
            "raw_title": self.raw_title,
            "raw_data": self.raw_data,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PriceRow":
        d = d.copy()
        d["condition"] = Condition(d["condition"])
        d["as_of"] = datetime.fromisoformat(d["as_of"])
        return cls(**d)


@dataclass
class FXRate:
    """Foreign exchange rate with provenance."""
    date: datetime
    from_currency: str
    to_currency: str
    rate: float
    source_url: str
    checked_date: datetime

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "from_currency": self.from_currency,
            "to_currency": self.to_currency,
            "rate": self.rate,
            "source_url": self.source_url,
            "checked_date": self.checked_date.isoformat(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "FXRate":
        d = d.copy()
        d["date"] = datetime.fromisoformat(d["date"])
        d["checked_date"] = datetime.fromisoformat(d["checked_date"])
        d["rate"] = float(d["rate"])
        return cls(**d)


@dataclass
class PartMatch:
    """Result of matching a raw title to a canonical part_id."""
    part_id: Optional[str]
    confidence: float
    matched_fields: dict = field(default_factory=dict)
    reason: str = ""