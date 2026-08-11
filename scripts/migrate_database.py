"""Safely migrate the configured database to the historical schema."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.database import create_db_engine
from retail_intelligence.migrations import migrate_database


if __name__ == "__main__":
    changes = migrate_database(create_db_engine())
    print("Migration completed: " + (", ".join(changes) if changes else "schema already up to date"))
