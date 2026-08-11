"""Read and enrich the ETL quality report for dashboard consumers."""

import json
from pathlib import Path
from typing import Any


def load_quality_report(path: Path) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "input_rows": 0, "output_rows": 0, "removed_invalid": 0,
        "removed_duplicates": 0, "rejection_reasons": {},
    }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        payload = {}
    report = defaults | {key: payload.get(key, value) for key, value in defaults.items()}
    input_rows = int(report["input_rows"] or 0)
    report["validity_rate"] = (float(report["output_rows"]) / input_rows * 100) if input_rows else 0.0
    return report
