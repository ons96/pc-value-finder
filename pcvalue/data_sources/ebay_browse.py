"""eBay Browse API adapter for new Buy-It-Now listings."""
import os
import json
import time
from datetime import datetime
from typing import Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from .adapter import PriceAdapter, CollectionResult
from .models import PriceRow, Condition, PartMatch
from .matcher import match_title_to_part


class EbayBrowseAdapter(PriceAdapter):
    """Adapter for eBay Browse API (Buy-It-Now new listings only)."""

    source_name = "ebay_browse"
    source_type = "api_verified"

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        region: str = "US",
        currency: str = "USD",
        rate_limit_delay: float = 1.0,
        max_retries: int = 3,
        part_catalog_path: Optional[str] = None,
    ):
        super().__init__(rate_limit_delay, max_retries)
        self.client_id = client_id or os.environ.get("EBAY_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("EBAY_CLIENT_SECRET")
        self.region = region.upper()
        self.currency = currency.upper()
        self._access_token: Optional[str] = None
        self._token_expiry = 0
        self._part_catalog: dict = {}
        if part_catalog_path:
            from .matcher import load_part_catalog
            self._part_catalog = load_part_catalog(part_catalog_path)

        self._marketplace_id = "EBAY_US" if self.region == "US" else "EBAY_CA"

    def is_available(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def _get_access_token(self) -> Optional[str]:
        """Get OAuth2 client credentials token."""
        if self._access_token and time.time() < self._token_expiry - 60:
            return self._access_token

        import base64
        credentials = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()

        data = urlencode({"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"}).encode()
        req = Request(
            "https://api.ebay.com/identity/v1/oauth2/token",
            data=data,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )

        try:
            with urlopen(req, timeout=10) as resp:
                token_data = json.loads(resp.read().decode())
                self._access_token = token_data["access_token"]
                self._token_expiry = time.time() + token_data["expires_in"]
                return self._access_token
        except (HTTPError, URLError, KeyError, json.JSONDecodeError) as e:
            return None

    def _search_listings(self, query: str, limit: int = 50) -> list[dict]:
        """Search for Buy-It-Now new listings."""
        token = self._get_access_token()
        if not token:
            return []

        params = {
            "q": query,
            "filter": f"buyingOptions:{{FIXED_PRICE}},conditions:{{NEW}},marketplaceId:{{{self._marketplace_id}}}",
            "limit": str(limit),
            "fieldgroups": "MATCHING_ITEMS",
        }

        url = f"https://api.ebay.com/buy/browse/v1/item_summary/search?{urlencode(params)}"
        req = Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-EBAY-C-MARKETPLACE-ID": self._marketplace_id,
            },
        )

        try:
            with urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
                return data.get("itemSummaries", [])
        except (HTTPError, URLError, json.JSONDecodeError):
            return []

    def collect(self, part_ids: Optional[list[str]] = None) -> CollectionResult:
        rows = []
        errors = []

        if not self.is_available():
            return CollectionResult(
                rows=[],
                errors=["eBay credentials not configured (EBAY_CLIENT_ID, EBAY_CLIENT_SECRET)"],
                source_name=self.source_name,
                collected_at=datetime.now(),
            )

        search_terms = self._get_search_terms(part_ids)

        for term in search_terms:
            self._rate_limit()
            listings = self._search_listings(term)

            for item in listings:
                try:
                    price_row = self._parse_listing(item)
                    if price_row:
                        rows.append(price_row)
                except Exception as e:
                    errors.append(f"Parse error for {item.get('itemId')}: {e}")

        return CollectionResult(
            rows=rows,
            errors=errors,
            source_name=self.source_name,
            collected_at=datetime.now(),
        )

    def _get_search_terms(self, part_ids: Optional[list[str]]) -> list[str]:
        """Generate search terms from part catalog or part_ids."""
        terms = []
        if part_ids:
            for pid in part_ids:
                if pid in self._part_catalog:
                    spec = self._part_catalog[pid]
                    terms.append(f"{spec.manufacturer} {spec.model}")
                else:
                    terms.append(pid)
        else:
            for spec in self._part_catalog.values():
                terms.append(f"{spec.manufacturer} {spec.model}")
        return terms[:20]  # Limit API calls

    def _parse_listing(self, item: dict) -> Optional[PriceRow]:
        """Parse an eBay listing into a PriceRow."""
        item_id = item.get("itemId")
        title = item.get("title", "")
        price_info = item.get("price", {})
        price_value = price_info.get("value")
        price_currency = price_info.get("currency", self.currency)

        if not item_id or not title or price_value is None:
            return None

        # Match to part catalog
        part_id = None
        confidence = 0.5
        if self._part_catalog:
            match = match_title_to_part(title, self._part_catalog)
            part_id = match.part_id
            confidence = match.confidence

        if not part_id:
            part_id = f"ebay_{item_id}"

        shipping_cost = None
        shipping_options = item.get("shippingOptions", [])
        if shipping_options:
            first_shipping = shipping_options[0].get("shippingCost", {})
            if first_shipping.get("value"):
                shipping_cost = float(first_shipping["value"])

        item_url = item.get("itemWebUrl", f"https://www.ebay.com/itm/{item_id}")

        return PriceRow(
            part_id=part_id,
            condition=Condition.NEW,
            price=float(price_value),
            currency=price_currency,
            region=self.region,
            source=self.source_name,
            source_url=item_url,
            as_of=datetime.now(),
            confidence=confidence,
            raw_title=title,
            shipping_cost=shipping_cost,
            tax_included=False,
            raw_data={"item_id": item_id, "marketplace": self._marketplace_id},
        )