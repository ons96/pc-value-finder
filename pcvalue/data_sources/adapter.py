"""Adapter interface and registry for price sources."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Iterator, Optional
import time
import random

from .models import PriceRow, Condition, PartMatch


@dataclass
class CollectionResult:
    """Result of a collection run."""
    rows: list[PriceRow]
    errors: list[str]
    source_name: str
    collected_at: datetime
    rate_limited: bool = False


class PriceAdapter(ABC):
    """Base class for price collection adapters."""

    source_name: str
    source_type: str  # "manual", "api_verified", "api_unverified"

    def __init__(self, rate_limit_delay: float = 1.0, max_retries: int = 3):
        self.rate_limit_delay = rate_limit_delay
        self.max_retries = max_retries
        self._last_request_time = 0.0

    def _rate_limit(self) -> None:
        """Enforce minimum delay between requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - elapsed)
        self._last_request_time = time.time()

    def _backoff(self, attempt: int) -> None:
        """Exponential backoff with jitter."""
        delay = (2 ** attempt) * self.rate_limit_delay + random.uniform(0, 0.5)
        time.sleep(delay)

    @abstractmethod
    def collect(self, part_ids: Optional[list[str]] = None) -> CollectionResult:
        """Collect prices for given part_ids (or all if None)."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if adapter can run (e.g., credentials present)."""
        pass

    def match_title(self, title: str, part_catalog: dict[str, dict]) -> PartMatch:
        """Match a raw title to a canonical part_id. Override for custom logic."""
        from .matcher import match_title_to_part
        return match_title_to_part(title, part_catalog)


class AdapterRegistry:
    """Registry of available price adapters."""

    def __init__(self):
        self._adapters: dict[str, PriceAdapter] = {}

    def register(self, adapter: PriceAdapter) -> None:
        self._adapters[adapter.source_name] = adapter

    def get(self, name: str) -> Optional[PriceAdapter]:
        return self._adapters.get(name)

    def all(self) -> list[PriceAdapter]:
        return list(self._adapters.values())

    def available(self) -> list[PriceAdapter]:
        return [a for a in self._adapters.values() if a.is_available()]

    def collect_all(self, part_ids: Optional[list[str]] = None) -> list[CollectionResult]:
        """Run collection on all available adapters."""
        results = []
        for adapter in self.available():
            try:
                result = adapter.collect(part_ids)
                results.append(result)
            except Exception as e:
                results.append(CollectionResult(
                    rows=[],
                    errors=[f"{adapter.source_name}: {e}"],
                    source_name=adapter.source_name,
                    collected_at=datetime.now(),
                ))
        return results


registry = AdapterRegistry()