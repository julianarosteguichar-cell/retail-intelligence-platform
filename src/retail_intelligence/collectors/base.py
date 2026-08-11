"""Reusable collector contract."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class CollectionMetrics:
    requests_made: int = 0
    pages_processed: int = 0
    received: int = 0
    normalized: int = 0
    rejected: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass(frozen=True)
class CollectionResult:
    data: pd.DataFrame
    metrics: CollectionMetrics


class Collector(Protocol):
    source: str

    def collect(self, run_id: str | None = None) -> CollectionResult:
        """Fetch and normalize observations without persisting them."""
        ...
