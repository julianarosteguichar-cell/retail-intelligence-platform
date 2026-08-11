import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture
def memory_engine():
    return create_engine("sqlite+pysqlite:///:memory:", future=True)
