from datetime import datetime, timezone

import pytest
import requests

from retail_intelligence.collectors.bestbuy import BestBuyCollector
from retail_intelligence.collectors.exceptions import (
    CollectorAuthenticationError, CollectorNetworkError, CollectorRateLimitError,
    CollectorResponseError,
)


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None, invalid_json=False):
        self.status_code = status
        self.payload = payload
        self.headers = headers or {}
        self.invalid_json = invalid_json

    def json(self):
        if self.invalid_json:
            raise ValueError("bad json")
        return self.payload


class FakeSession:
    def __init__(self, events):
        self.events = list(events)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        event = self.events.pop(0)
        if isinstance(event, Exception):
            raise event
        return event


def product(**changes):
    value = {
        "sku": 123, "name": "Notebook X", "manufacturer": "HP", "modelNumber": "HP-X",
        "categoryPath": [{"name": "Electronics"}, {"name": "Laptops"}],
        "salePrice": 999.99, "regularPrice": 1099.99,
        "url": "https://example.invalid/123", "image": "https://example.invalid/123.jpg",
        "onlineAvailability": True,
    }
    value.update(changes)
    return value


def payload(products=None, total_pages=1):
    return {"products": products if products is not None else [product()], "totalPages": total_pages}


def collector(events, **kwargs):
    return BestBuyCollector(
        api_key="test-key", categories=("category1",), session=FakeSession(events),
        max_pages=kwargs.pop("max_pages", 3), max_retries=kwargs.pop("max_retries", 2),
        sleep=kwargs.pop("sleep", lambda _: None), monotonic=kwargs.pop("monotonic", lambda: 1.0),
        now=lambda: datetime(2026, 7, 15, tzinfo=timezone.utc), **kwargs,
    )


def test_valid_response_maps_canonical_fields_and_currency():
    result = collector([FakeResponse(payload=payload())]).collect("run-1")
    row = result.data.iloc[0]
    assert row["external_product_id"] == "123"
    assert row["currency"] == "USD"
    assert row["brand"] == "HP"
    assert row["category"] == "Laptops"
    assert row["source"] == "bestbuy_products_api"
    assert result.metrics.to_dict() == {"requests_made": 1, "pages_processed": 1, "received": 1, "normalized": 1, "rejected": 0}


@pytest.mark.parametrize("brand", ["HP", "LG", "JBL"])
def test_collector_preserves_brand_acronyms(brand):
    result = collector([FakeResponse(payload=payload([product(manufacturer=brand)]))]).collect()
    assert result.data.iloc[0]["brand"] == brand


def test_pagination_and_page_limit_are_respected():
    instance = collector([FakeResponse(payload=payload(total_pages=5)), FakeResponse(payload=payload(total_pages=5))], max_pages=2)
    result = instance.collect()
    assert len(instance.session.calls) == 2
    assert result.metrics.pages_processed == 2


def test_rate_limit_waits_between_requests():
    waits = []
    instance = collector([FakeResponse(payload=payload(total_pages=2)), FakeResponse(payload=payload())],
                         max_pages=2, sleep=waits.append, monotonic=lambda: 0.0)
    instance.collect()
    assert any(wait >= 0.2 for wait in waits)


@pytest.mark.parametrize("status", [401, 403])
def test_authentication_errors_are_not_retried(status):
    instance = collector([FakeResponse(status=status, payload={})])
    with pytest.raises(CollectorAuthenticationError):
        instance.collect()
    assert len(instance.session.calls) == 1


def test_timeout_is_retried_then_classified():
    instance = collector([requests.Timeout(), requests.Timeout()], max_retries=1)
    with pytest.raises(CollectorNetworkError):
        instance.collect()
    assert len(instance.session.calls) == 2


@pytest.mark.parametrize("status,error", [(429, CollectorRateLimitError), (500, CollectorResponseError)])
def test_retryable_http_errors_retry_until_limit(status, error):
    instance = collector([FakeResponse(status=status, payload={}), FakeResponse(status=status, payload={})], max_retries=1)
    with pytest.raises(error):
        instance.collect()
    assert len(instance.session.calls) == 2


@pytest.mark.parametrize("status", [429, 500])
def test_retryable_http_error_can_recover(status):
    instance = collector([FakeResponse(status=status, payload={}), FakeResponse(payload=payload())], max_retries=1)
    assert len(instance.collect().data) == 1


def test_bad_request_is_not_retried():
    from retail_intelligence.collectors.exceptions import CollectorRequestError
    instance = collector([FakeResponse(status=400, payload={})])
    with pytest.raises(CollectorRequestError):
        instance.collect()
    assert len(instance.session.calls) == 1


def test_invalid_json_is_classified():
    with pytest.raises(CollectorResponseError):
        collector([FakeResponse(invalid_json=True)]).collect()


def test_missing_sku_and_missing_price_are_rejected():
    result = collector([FakeResponse(payload=payload([
        product(sku=None), product(salePrice=None, regularPrice=None), product(manufacturer=None),
    ]))]).collect()
    assert result.data.empty
    assert result.metrics.rejected == 3


def test_model_falls_back_to_sku_and_regular_price():
    result = collector([FakeResponse(payload=payload([product(modelNumber="", salePrice=None)]))]).collect()
    assert result.data.iloc[0]["model"] == "123"
    assert result.data.iloc[0]["price"] == 1099.99
