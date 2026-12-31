"""Tests for eBay Browse adapter (with mocked API)."""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

from pcvalue.data_sources.ebay_browse import EbayBrowseAdapter
from pcvalue.data_sources.models import PriceRow, Condition
from pcvalue.data_sources.adapter import CollectionResult


def test_ebay_adapter_not_available_without_credentials():
    adapter = EbayBrowseAdapter(client_id=None, client_secret=None)
    assert not adapter.is_available()

    adapter = EbayBrowseAdapter(client_id="test", client_secret=None)
    assert not adapter.is_available()

    adapter = EbayBrowseAdapter(client_id=None, client_secret="test")
    assert not adapter.is_available()


def test_ebay_adapter_available_with_credentials():
    adapter = EbayBrowseAdapter(client_id="test_id", client_secret="test_secret")
    assert adapter.is_available()


@patch("pcvalue.data_sources.ebay_browse.urlopen")
def test_ebay_get_access_token(mock_urlopen):
    mock_response = MagicMock()
    mock_response.read.return_value = b'{"access_token": "test_token", "expires_in": 7200}'
    mock_response.__enter__ = MagicMock(return_value=mock_response)
    mock_response.__exit__ = MagicMock(return_value=None)
    mock_urlopen.return_value = mock_response

    adapter = EbayBrowseAdapter(client_id="test_id", client_secret="test_secret")
    token = adapter._get_access_token()

    assert token == "test_token"
    mock_urlopen.assert_called_once()


@patch("pcvalue.data_sources.ebay_browse.urlopen")
def test_ebay_search_listings(mock_urlopen):
    mock_token_response = MagicMock()
    mock_token_response.read.return_value = b'{"access_token": "test_token", "expires_in": 7200}'
    mock_token_response.__enter__ = MagicMock(return_value=mock_token_response)
    mock_token_response.__exit__ = MagicMock(return_value=None)

    mock_search_response = MagicMock()
    mock_search_response.read.return_value = b'''{
        "itemSummaries": [
            {
                "itemId": "12345",
                "title": "Intel Core i5-12600K Processor",
                "price": {"value": "289.99", "currency": "USD"},
                "shippingOptions": [{"shippingCost": {"value": "10.00", "currency": "USD"}}],
                "itemWebUrl": "https://www.ebay.com/itm/12345"
            }
        ]
    }'''
    mock_search_response.__enter__ = MagicMock(return_value=mock_search_response)
    mock_search_response.__exit__ = MagicMock(return_value=None)

    mock_urlopen.side_effect = [mock_token_response, mock_search_response]

    adapter = EbayBrowseAdapter(
        client_id="test_id",
        client_secret="test_secret",
        region="US",
        currency="USD",
    )

    listings = adapter._search_listings("i5-12600K")

    assert len(listings) == 1
    assert listings[0]["itemId"] == "12345"
    assert listings[0]["title"] == "Intel Core i5-12600K Processor"


@patch("pcvalue.data_sources.ebay_browse.urlopen")
def test_ebay_collect_skips_without_credentials(mock_urlopen):
    adapter = EbayBrowseAdapter(client_id=None, client_secret=None)

    result = adapter.collect()

    assert isinstance(result, CollectionResult)
    assert len(result.rows) == 0
    assert len(result.errors) == 1
    assert "credentials not configured" in result.errors[0]
    mock_urlopen.assert_not_called()


def test_ebay_parse_listing():
    adapter = EbayBrowseAdapter(
        client_id="test_id",
        client_secret="test_secret",
    )

    item = {
        "itemId": "12345",
        "title": "Intel Core i5-12600K Processor",
        "price": {"value": "289.99", "currency": "USD"},
        "shippingOptions": [{"shippingCost": {"value": "10.00", "currency": "USD"}}],
        "itemWebUrl": "https://www.ebay.com/itm/12345",
    }

    row = adapter._parse_listing(item)

    assert row is not None
    assert row.part_id == "ebay_12345"  # No catalog match
    assert row.condition == Condition.NEW
    assert row.price == 289.99
    assert row.currency == "USD"
    assert row.region == "US"
    assert row.source == "ebay_browse"
    assert row.shipping_cost == 10.0
    assert row.tax_included is False
    assert row.confidence == 0.5  # Default when no catalog match