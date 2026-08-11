"""Generate a reproducible, realistic synthetic electronics price dataset."""

from __future__ import annotations

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.config import settings

CATEGORIES = {
    "Laptops": (650, 2600),
    "Smartphones": (220, 1800),
    "Tablets": (180, 1300),
    "Monitors": (140, 1100),
    "Headphones": (35, 520),
    "Smartwatches": (90, 850),
    "Cameras": (380, 3200),
    "Storage": (45, 680),
}
BRANDS = ["Auron", "Nexora", "Veltrix", "Orbyte", "Lumexa", "Klyro", "Zenvox", "Quantix"]
RETAILERS = ["NovaMarket", "ElectroHub", "ByteStore", "TechPlaza", "DigitalPoint"]
PREFIXES = ["Air", "Core", "Edge", "Flex", "Max", "Neo", "Prime", "Pro", "Ultra", "Vision"]


def build_dataset(rows: int = 600, seed: int = 42) -> pd.DataFrame:
    if rows < 500:
        raise ValueError("The portfolio dataset must contain at least 500 rows.")
    rng = random.Random(seed)
    product_pool: list[dict[str, object]] = []
    for number in range(1, 181):
        category = rng.choice(list(CATEGORIES))
        brand = rng.choice(BRANDS)
        model = f"{brand[:2].upper()}-{rng.choice(PREFIXES).upper()}-{number:04d}"
        product_pool.append({"product": f"{brand} {rng.choice(PREFIXES)} {number}", "brand": brand,
                             "category": category, "model": model,
                             "base_price": rng.uniform(*CATEGORIES[category])})

    records = []
    start = date(2026, 1, 1)
    for idx in range(rows):
        item = rng.choice(product_pool)
        retailer = rng.choice(RETAILERS)
        price = round(float(item["base_price"]) * rng.uniform(0.88, 1.16), 2)
        observed = start + timedelta(days=rng.randint(0, 180))
        records.append({
            "product": item["product"], "brand": item["brand"], "category": item["category"],
            "model": item["model"], "retailer": retailer, "price": price,
            "url": f"https://example.invalid/{retailer.lower()}/{str(item['model']).lower()}",
            "observed_at": observed.isoformat(),
        })

    frame = pd.DataFrame(records)
    # Controlled data-quality issues make the ETL demonstrable.
    frame = pd.concat([frame, frame.iloc[:8]], ignore_index=True)
    frame.loc[10:14, "brand"] = frame.loc[10:14, "brand"].str.upper() + " "
    frame.loc[20:24, "category"] = frame.loc[20:24, "category"].str.lower()
    frame.loc[30, "price"] = -10
    frame.loc[31, "price"] = None
    return frame


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=600)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    output = settings.raw_data_path
    output.parent.mkdir(parents=True, exist_ok=True)
    data = build_dataset(args.rows, args.seed)
    data.to_csv(output, index=False)
    print(f"Generated {len(data)} raw rows at {output}")


if __name__ == "__main__":
    main()
