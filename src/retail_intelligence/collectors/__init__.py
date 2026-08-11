"""External data collectors."""

from retail_intelligence.collectors.base import CollectionMetrics, CollectionResult, Collector
from retail_intelligence.collectors.bestbuy import BestBuyCollector

__all__ = ["BestBuyCollector", "CollectionMetrics", "CollectionResult", "Collector"]
