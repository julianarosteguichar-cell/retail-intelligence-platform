"""Reusable business metrics, filters and product comparison logic."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class FilterSelection:
    brands: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    retailers: tuple[str, ...] = ()
    minimum_price: float | None = None
    maximum_price: float | None = None
    search: str = ""
    sources: tuple[str, ...] = ()
    currencies: tuple[str, ...] = ()


def filter_products(frame: pd.DataFrame, selection: FilterSelection) -> pd.DataFrame:
    """Apply all dashboard filters while safely handling missing values."""
    if frame.empty:
        return frame.copy()

    mask = pd.Series(True, index=frame.index)
    if selection.brands:
        mask &= frame["brand"].isin(selection.brands)
    if selection.categories:
        mask &= frame["category"].isin(selection.categories)
    if selection.retailers:
        mask &= frame["retailer"].isin(selection.retailers)
    if selection.sources and "source" in frame:
        mask &= frame["source"].isin(selection.sources)
    if selection.currencies and "currency" in frame:
        mask &= frame["currency"].isin(selection.currencies)

    prices = pd.to_numeric(frame["price"], errors="coerce")
    if selection.minimum_price is not None:
        mask &= prices.ge(selection.minimum_price)
    if selection.maximum_price is not None:
        mask &= prices.le(selection.maximum_price)

    query = selection.search.strip()
    if query:
        searchable = frame["product"].fillna("").astype(str) + " " + frame["model"].fillna("").astype(str)
        mask &= searchable.str.contains(query, case=False, regex=False, na=False)
    return frame.loc[mask].copy()


def calculate_kpis(frame: pd.DataFrame) -> dict[str, float | int]:
    prices = pd.to_numeric(frame.get("price", pd.Series(dtype=float)), errors="coerce").dropna()
    return {
        "records": int(len(frame)),
        "products": int(frame["product"].nunique(dropna=True)) if "product" in frame else 0,
        "models": int(frame["model"].nunique(dropna=True)) if "model" in frame else 0,
        "brands": int(frame["brand"].nunique(dropna=True)) if "brand" in frame else 0,
        "retailers": int(frame["retailer"].nunique(dropna=True)) if "retailer" in frame else 0,
        "average_price": float(prices.mean()) if not prices.empty else 0.0,
        "minimum_price": float(prices.min()) if not prices.empty else 0.0,
        "maximum_price": float(prices.max()) if not prices.empty else 0.0,
    }


def price_gaps(frame: pd.DataFrame, limit: int = 15) -> pd.DataFrame:
    columns = ["product", "model", "retailers", "min_price", "max_price", "average_price", "price_gap", "gap_pct"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    grouped = frame.groupby(["product", "model"], as_index=False, dropna=False).agg(
        retailers=("retailer", "nunique"), min_price=("price", "min"),
        max_price=("price", "max"), average_price=("price", "mean")
    )
    grouped = grouped[grouped["retailers"] > 1].copy()
    grouped["price_gap"] = grouped["max_price"] - grouped["min_price"]
    grouped["gap_pct"] = grouped["price_gap"].div(grouped["min_price"].replace(0, pd.NA)).mul(100).fillna(0)
    return grouped.sort_values("price_gap", ascending=False).head(limit).reset_index(drop=True)[columns]


def compare_model(frame: pd.DataFrame, model: str) -> tuple[dict[str, float | int], pd.DataFrame]:
    """Return comparison metrics and retailer detail for one model."""
    detail = frame.loc[frame["model"].eq(model)].copy()
    detail["price"] = pd.to_numeric(detail["price"], errors="coerce")
    detail = detail.dropna(subset=["price"]).sort_values("price")
    prices = detail["price"]
    minimum = float(prices.min()) if not prices.empty else 0.0
    maximum = float(prices.max()) if not prices.empty else 0.0
    difference = maximum - minimum
    metrics = {
        "retailers": int(detail["retailer"].nunique()) if not detail.empty else 0,
        "minimum_price": minimum,
        "maximum_price": maximum,
        "average_price": float(prices.mean()) if not prices.empty else 0.0,
        "absolute_difference": difference,
        "percentage_difference": (difference / minimum * 100) if minimum > 0 else 0.0,
    }
    return metrics, detail


def category_average_prices(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby("category", as_index=False)["price"].mean().sort_values("price", ascending=False)


def retailer_product_counts(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby("retailer", as_index=False).agg(products=("model", "nunique")).sort_values("products", ascending=False)


def brand_product_share(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby("brand", as_index=False).agg(products=("model", "nunique")).sort_values("products", ascending=False)
