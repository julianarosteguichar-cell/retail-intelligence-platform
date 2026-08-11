"""Canonical and source-specific normalization rules."""

from __future__ import annotations

import re

import pandas as pd

DEMO_BRANDS = {
    name.lower(): name
    for name in ("Auron", "Nexora", "Veltrix", "Orbyte", "Lumexa", "Klyro", "Zenvox", "Quantix")
}
COMMON_BRAND_ALIASES = {
    "hp": "HP",
    "hewlett packard": "HP",
    "lg": "LG",
    "lg electronics": "LG",
    "jbl": "JBL",
    "asus": "ASUS",
}
DEMO_CATEGORIES = {
    name.lower(): name
    for name in ("Laptops", "Smartphones", "Tablets", "Monitors", "Headphones", "Smartwatches", "Cameras", "Storage")
}


def clean_text(value: object) -> str | None:
    if value is None or bool(pd.isna(value)):
        return None
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    return cleaned or None


def normalize_brand(value: object, source: str = "") -> str | None:
    """Preserve canonical acronyms while keeping unknown real brands intact."""
    cleaned = clean_text(value)
    if not cleaned:
        return None
    key = cleaned.casefold()
    if key in COMMON_BRAND_ALIASES:
        return COMMON_BRAND_ALIASES[key]
    if source.startswith("demo") or source in {"legacy_demo", "test"}:
        return DEMO_BRANDS.get(key, cleaned)
    return cleaned


def normalize_category(value: object, source: str = "") -> str | None:
    cleaned = clean_text(value)
    if not cleaned:
        return None
    if source.startswith("demo") or source in {"legacy_demo", "test"}:
        return DEMO_CATEGORIES.get(cleaned.casefold(), cleaned)
    return cleaned


def normalize_stock(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "in_stock" if value else "out_of_stock"
    cleaned = clean_text(value)
    if not cleaned:
        return None
    key = cleaned.casefold().replace(" ", "_")
    aliases = {"available": "in_stock", "in_stock": "in_stock", "sold_out": "out_of_stock", "out_of_stock": "out_of_stock"}
    return aliases.get(key, "unknown")
