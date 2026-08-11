"""Extract raw product observations."""

from pathlib import Path
import pandas as pd


def extract_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input dataset not found: {path}")
    return pd.read_csv(path)
