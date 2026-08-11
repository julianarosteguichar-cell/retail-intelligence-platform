"""SQLAlchemy engine and session helpers."""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from retail_intelligence.config import settings


def create_db_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)
