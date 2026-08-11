"""Official Best Buy Products API collector."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import math
import re
import time
from typing import Callable

import pandas as pd
import requests

from retail_intelligence.collectors.base import CollectionMetrics, CollectionResult
from retail_intelligence.collectors.exceptions import (
    CollectorAuthenticationError,
    CollectorConfigurationError,
    CollectorNetworkError,
    CollectorRateLimitError,
    CollectorRequestError,
    CollectorResponseError,
)
from retail_intelligence.config import settings
from retail_intelligence.logging_config import configure_logging, log_event
from retail_intelligence.normalization import normalize_brand, normalize_category, normalize_stock

CANONICAL_COLUMNS = [
    "product", "brand", "category", "model", "retailer", "price", "currency",
    "url", "observed_at", "source", "external_product_id", "stock", "image_url",
]


class BestBuyCollector:
    source = "bestbuy_products_api"
    retailer = "Best Buy"
    minimum_interval_seconds = 0.2

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        currency: str | None = None,
        categories: tuple[str, ...] | None = None,
        max_pages: int | None = None,
        page_size: int | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        session: requests.Session | None = None,
        logger: logging.Logger | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.api_key = settings.bestbuy_api_key if api_key is None else api_key
        self.base_url = (base_url or settings.bestbuy_api_base_url).rstrip("/")
        self.currency = (currency or settings.bestbuy_currency).upper()
        self.categories = settings.bestbuy_categories if categories is None else categories
        self.max_pages = max_pages if max_pages is not None else settings.bestbuy_max_pages
        self.page_size = page_size if page_size is not None else settings.bestbuy_page_size
        self.timeout_seconds = timeout_seconds if timeout_seconds is not None else settings.bestbuy_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.bestbuy_max_retries
        self.session = session or requests.Session()
        self.logger = logger or configure_logging()
        self.sleep = sleep
        self.monotonic = monotonic
        self.now = now or (lambda: datetime.now(timezone.utc))
        self._last_request_at: float | None = None
        self._requests_made = 0
        self._pages_processed = 0

    @property
    def runtime_metrics(self) -> dict[str, int]:
        """Expose safe partial metrics when collection fails before returning a result."""
        return {"requests_made": self._requests_made, "pages_processed": self._pages_processed}

    def _validate_configuration(self) -> None:
        if not self.api_key.strip():
            raise CollectorConfigurationError("BESTBUY_API_KEY is required for the Best Buy collector")
        if not self.categories:
            raise CollectorConfigurationError("BESTBUY_CATEGORIES must contain at least one verified category ID")
        if any(not re.fullmatch(r"[A-Za-z0-9_-]+", item) for item in self.categories):
            raise CollectorConfigurationError("BESTBUY_CATEGORIES contains an invalid category ID")
        if self.max_pages < 1 or not 1 <= self.page_size <= 100:
            raise CollectorConfigurationError("BESTBUY_MAX_PAGES must be positive and BESTBUY_PAGE_SIZE must be 1..100")

    def _rate_limit(self) -> None:
        now = self.monotonic()
        if self._last_request_at is not None:
            remaining = self.minimum_interval_seconds - (now - self._last_request_at)
            if remaining > 0:
                self.sleep(remaining)
                now = self.monotonic()
        self._last_request_at = now

    def _get_page(self, category: str, page: int, run_id: str | None) -> dict:
        url = f"{self.base_url}/products(categoryPath.id={category}&active=true)"
        params = {
            "apiKey": self.api_key,
            "format": "json",
            "page": page,
            "pageSize": self.page_size,
            "show": "sku,name,manufacturer,categoryPath,modelNumber,salePrice,regularPrice,url,image,onlineAvailability",
        }
        for attempt in range(self.max_retries + 1):
            self._rate_limit()
            try:
                response = self.session.get(url, params=params, timeout=self.timeout_seconds)
                self._requests_made += 1
            except (requests.Timeout, requests.ConnectionError) as exc:
                self._requests_made += 1
                if attempt >= self.max_retries:
                    raise CollectorNetworkError("Best Buy request failed after retry limit") from exc
                self._retry_wait(attempt, run_id, "network")
                continue
            except requests.RequestException as exc:
                self._requests_made += 1
                raise CollectorNetworkError("Best Buy request failed") from exc

            if response.status_code in {401, 403}:
                raise CollectorAuthenticationError("Best Buy authentication was rejected")
            if response.status_code == 429:
                if attempt >= self.max_retries:
                    raise CollectorRateLimitError("Best Buy rate limit persisted after retry limit")
                self._retry_wait(attempt, run_id, "rate_limit", response.headers.get("Retry-After"))
                continue
            if 500 <= response.status_code <= 599:
                if attempt >= self.max_retries:
                    raise CollectorResponseError(f"Best Buy service returned HTTP {response.status_code}")
                self._retry_wait(attempt, run_id, "server")
                continue
            if 400 <= response.status_code <= 499:
                raise CollectorRequestError(f"Best Buy request was rejected with HTTP {response.status_code}")
            try:
                payload = response.json()
            except ValueError as exc:
                raise CollectorResponseError("Best Buy returned invalid JSON") from exc
            if not isinstance(payload, dict):
                raise CollectorResponseError("Best Buy returned an unexpected response shape")
            return payload
        raise CollectorResponseError("Best Buy request did not return a response")

    def _retry_wait(self, attempt: int, run_id: str | None, reason: str, retry_after: str | None = None) -> None:
        try:
            delay = min(float(retry_after), 30.0) if retry_after else min(2 ** attempt, 8)
        except (TypeError, ValueError):
            delay = min(2 ** attempt, 8)
        log_event(self.logger, logging.WARNING, "collector_retry", "External request retry scheduled", run_id,
                  source=self.source, reason=reason, attempt=attempt + 1, wait_seconds=delay)
        self.sleep(delay)

    def _normalize_product(self, item: dict, observed_at, run_id: str | None) -> dict | None:
        sku = item.get("sku")
        manufacturer = normalize_brand(item.get("manufacturer"), self.source)
        price = item.get("salePrice")
        if price is None:
            price = item.get("regularPrice")
        try:
            numeric_price = float(price)
        except (TypeError, ValueError):
            numeric_price = math.nan
        reasons = []
        if sku is None or not str(sku).strip():
            reasons.append("missing_sku")
        if not manufacturer:
            reasons.append("missing_manufacturer")
        if not math.isfinite(numeric_price) or numeric_price <= 0:
            reasons.append("missing_or_invalid_price")
        category_path = item.get("categoryPath") or []
        category_names = [entry.get("name") for entry in category_path if isinstance(entry, dict) and entry.get("name")]
        category = normalize_category(category_names[-1] if category_names else None, self.source)
        if not item.get("name") or not category or not item.get("url"):
            reasons.append("missing_required_product_fields")
        if reasons:
            log_event(self.logger, logging.WARNING, "collector_record_rejected", "External product rejected", run_id,
                      source=self.source, reasons=reasons)
            return None
        sku_text = str(sku).strip()
        model = str(item.get("modelNumber") or sku_text).strip()
        return {
            "product": str(item["name"]).strip(),
            "brand": manufacturer,
            "category": category,
            "model": model,
            "retailer": self.retailer,
            "price": round(numeric_price, 2),
            "currency": self.currency,
            "url": str(item["url"]).strip(),
            "observed_at": observed_at,
            "source": self.source,
            "external_product_id": sku_text,
            "stock": normalize_stock(item.get("onlineAvailability")),
            "image_url": str(item["image"]).strip() if item.get("image") else None,
        }

    def collect(self, run_id: str | None = None) -> CollectionResult:
        self._validate_configuration()
        self._requests_made = 0
        self._pages_processed = 0
        self._last_request_at = None
        observed_at = self.now().date()
        rows: list[dict] = []
        received = rejected = pages = 0
        stop = False
        for category in self.categories:
            page = 1
            while not stop:
                payload = self._get_page(category, page, run_id)
                products = payload.get("products", [])
                if not isinstance(products, list):
                    raise CollectorResponseError("Best Buy products payload is not a list")
                pages += 1
                self._pages_processed = pages
                received += len(products)
                for item in products:
                    normalized = self._normalize_product(item, observed_at, run_id) if isinstance(item, dict) else None
                    if normalized is None:
                        rejected += 1
                    else:
                        rows.append(normalized)
                try:
                    total_pages = max(int(payload.get("totalPages") or page), page)
                except (TypeError, ValueError) as exc:
                    raise CollectorResponseError("Best Buy returned an invalid totalPages value") from exc
                stop = pages >= self.max_pages
                if stop or page >= total_pages:
                    break
                page += 1
            if stop:
                break
        metrics = CollectionMetrics(self._requests_made, pages, received, len(rows), rejected)
        log_event(self.logger, logging.INFO, "collector_finished", "External collection completed", run_id,
                  source=self.source, **metrics.to_dict())
        return CollectionResult(pd.DataFrame(rows, columns=CANONICAL_COLUMNS), metrics)
