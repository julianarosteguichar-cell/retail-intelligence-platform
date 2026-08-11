"""Historical price generation, metrics and rankings."""

from __future__ import annotations

import hashlib
import random
from datetime import date

import pandas as pd


def generate_history(base: pd.DataFrame, start: date, end: date, seed: int = 42) -> pd.DataFrame:
    """Generate deterministic daily price walks for each model-retailer pair."""
    if end < start:
        raise ValueError("History end date must not precede start date.")
    required = {"product", "brand", "category", "model", "retailer", "price", "url"}
    missing = required - set(base.columns)
    if missing:
        raise ValueError(f"Missing history base columns: {', '.join(sorted(missing))}")

    pairs = base.dropna(subset=["model", "retailer", "price"]).copy()
    pairs["price"] = pd.to_numeric(pairs["price"], errors="coerce")
    pairs = pairs.dropna(subset=["price"]).groupby(["model", "retailer"], as_index=False).agg(
        product=("product", "first"), brand=("brand", "first"), category=("category", "first"),
        price=("price", "median"), url=("url", "first")
    )
    # A fixed simulation anchor makes separate date batches part of the same
    # deterministic price walk instead of restarting prices on every run.
    simulation_dates = pd.date_range(date(2026, 1, 1), end, freq="D")
    records: list[dict[str, object]] = []
    for pair in pairs.itertuples(index=False):
        stable = int(hashlib.sha256(f"{seed}|{pair.model}|{pair.retailer}".encode()).hexdigest()[:16], 16)
        rng = random.Random(stable)
        current = max(float(pair.price), 0.01)
        for observed in simulation_dates:
            # Small market movement plus occasional, short-lived promotions.
            movement = rng.gauss(0.0002, 0.006)
            if rng.random() < 0.025:
                movement -= rng.uniform(0.02, 0.08)
            current = max(current * (1 + movement), 0.01)
            if observed.date() >= start:
                records.append({
                    "product": pair.product, "brand": pair.brand, "category": pair.category,
                    "model": pair.model, "retailer": pair.retailer, "price": round(current, 2),
                    "url": pair.url, "observed_at": observed.date().isoformat(),
                })
    return pd.DataFrame(records)


def historical_metrics(frame: pd.DataFrame) -> dict[str, object]:
    ordered = frame.copy()
    ordered["observed_at"] = pd.to_datetime(ordered["observed_at"], errors="coerce")
    ordered["price"] = pd.to_numeric(ordered["price"], errors="coerce")
    ordered = ordered.dropna(subset=["observed_at", "price"]).sort_values("observed_at")
    if ordered.empty:
        return {"current_price": 0.0, "previous_price": 0.0, "absolute_change": 0.0,
                "percentage_change": 0.0, "minimum_price": 0.0, "maximum_price": 0.0,
                "average_price": 0.0, "last_change_at": None, "change_count": 0}
    prices = ordered["price"]
    current = float(prices.iloc[-1])
    previous = float(prices.iloc[-2]) if len(prices) > 1 else current
    absolute = current - previous
    changed = ordered.loc[prices.ne(prices.shift())]
    last_change = changed["observed_at"].iloc[-1] if len(changed) > 1 else None
    return {
        "current_price": current, "previous_price": previous, "absolute_change": absolute,
        "percentage_change": (absolute / previous * 100) if previous > 0 else 0.0,
        "minimum_price": float(prices.min()), "maximum_price": float(prices.max()),
        "average_price": float(prices.mean()), "last_change_at": last_change,
        "change_count": int(prices.ne(prices.shift()).sum() - 1),
    }


def period_variation(frame: pd.DataFrame) -> dict[str, float]:
    ordered = frame.sort_values("observed_at")
    if ordered.empty:
        return {"absolute": 0.0, "percentage": 0.0}
    first, last = float(ordered.iloc[0]["price"]), float(ordered.iloc[-1]["price"])
    return {"absolute": last - first, "percentage": ((last - first) / first * 100) if first > 0 else 0.0}


def historical_rankings(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    columns = ["product", "model", "retailer", "first_price", "last_price", "variation_pct", "volatility"]
    if frame.empty:
        empty = pd.DataFrame(columns=columns)
        return {key: empty.copy() for key in ("increases", "decreases", "volatile", "unchanged", "retailers")}
    ordered = frame.sort_values("observed_at")
    summary = ordered.groupby(["product", "model", "retailer"], as_index=False).agg(
        first_price=("price", "first"), last_price=("price", "last"), volatility=("price", "std"),
        observations=("price", "size"), unique_prices=("price", "nunique")
    )
    summary["volatility"] = summary["volatility"].fillna(0)
    summary["variation_pct"] = (summary["last_price"] - summary["first_price"]).div(
        summary["first_price"].replace(0, pd.NA)).mul(100).fillna(0)
    retailer = summary.groupby("retailer", as_index=False).agg(variation_pct=("variation_pct", "mean")).sort_values("variation_pct", ascending=False)
    return {
        "increases": summary.loc[summary["variation_pct"].gt(0)].sort_values("variation_pct", ascending=False).head(10),
        "decreases": summary.loc[summary["variation_pct"].lt(0)].sort_values("variation_pct").head(10),
        "volatile": summary.sort_values("volatility", ascending=False).head(10),
        "unchanged": summary.loc[summary["unique_prices"].eq(1)].head(10),
        "retailers": retailer,
    }
