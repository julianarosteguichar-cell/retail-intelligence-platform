"""Clean, normalize, validate and deduplicate product observations."""

from dataclasses import dataclass, asdict, field
import numpy as np
import pandas as pd

from retail_intelligence.config import settings
from retail_intelligence.normalization import clean_text, normalize_brand, normalize_category, normalize_stock

REQUIRED_COLUMNS = [
    "product", "brand", "category", "model", "retailer", "price", "currency",
    "url", "observed_at", "source", "external_product_id",
]
OPTIONAL_COLUMNS = ["stock", "image_url"]


@dataclass(frozen=True)
class QualityReport:
    input_rows: int
    output_rows: int
    removed_invalid: int
    removed_duplicates: int
    rejection_reasons: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, int | dict[str, int]]:
        return asdict(self)


def prepare_legacy_observations(raw: pd.DataFrame, source: str, currency: str | None = None) -> pd.DataFrame:
    """Adapt pre-canonical demo inputs while leaving explicit external fields strict."""
    prepared = raw.copy()
    if "source" not in prepared:
        # Operational batch names belong in pipeline_runs; legacy observations share one stable source.
        prepared["source"] = "demo"
    if "currency" not in prepared:
        prepared["currency"] = currency or settings.demo_currency
    if "external_product_id" not in prepared:
        prepared["external_product_id"] = "legacy:" + prepared["model"].astype("string").str.strip()
    return prepared


def transform_products(raw: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    missing = sorted(set(REQUIRED_COLUMNS) - set(raw.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    frame = raw[REQUIRED_COLUMNS + [column for column in OPTIONAL_COLUMNS if column in raw]].copy()
    for column in OPTIONAL_COLUMNS:
        if column not in frame:
            frame[column] = None
    for column in ["product", "model", "retailer", "url", "source", "external_product_id", "image_url"]:
        frame[column] = frame[column].map(clean_text)
    frame["brand"] = [normalize_brand(value, source or "") for value, source in zip(frame["brand"], frame["source"])]
    frame["category"] = [normalize_category(value, source or "") for value, source in zip(frame["category"], frame["source"])]
    frame["stock"] = frame["stock"].map(normalize_stock)
    frame["currency"] = frame["currency"].astype("string").str.strip().str.upper()
    frame["price"] = pd.to_numeric(frame["price"], errors="coerce").round(2)
    frame["observed_at"] = pd.to_datetime(frame["observed_at"], errors="coerce").dt.date

    text_required = ["product", "brand", "category", "model", "retailer", "url", "source", "external_product_id"]
    required_valid = frame[text_required].notna().all(axis=1)
    currency_valid = frame["currency"].isin({item.upper() for item in settings.supported_currencies})
    finite = pd.Series(np.isfinite(frame["price"].astype(float)), index=frame.index)
    maximum = frame["currency"].map(settings.price_max_by_currency).fillna(settings.price_max_default)
    price_valid = finite & frame["price"].gt(0) & frame["price"].le(maximum)
    date_valid = frame["observed_at"].notna()
    url_valid = frame["url"].str.startswith(("http://", "https://"), na=False)
    valid = required_valid & price_valid & currency_valid & date_valid & url_valid
    rejection_reasons = {
        "Missing required fields": int((~required_valid).sum()),
        "Invalid price": int((~price_valid).sum()),
        "Unsupported or missing currency": int((~currency_valid).sum()),
        "Invalid date": int((~date_valid).sum()),
        "Invalid URL": int((~url_valid).sum()),
    }
    rejection_reasons = {reason: count for reason, count in rejection_reasons.items() if count}
    removed_invalid = int((~valid).sum())
    frame = frame.loc[valid]
    before_deduplication = len(frame)
    frame = frame.drop_duplicates(subset=["source", "external_product_id", "retailer", "observed_at"], keep="last")
    frame = frame.sort_values(["category", "brand", "model", "retailer"]).reset_index(drop=True)
    report = QualityReport(len(raw), len(frame), removed_invalid, before_deduplication - len(frame), rejection_reasons)
    return frame, report
