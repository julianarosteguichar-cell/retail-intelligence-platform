"""Application settings and portable project paths."""

from dataclasses import dataclass, field
from pathlib import Path
import os

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv_env(name: str, default: str = "") -> tuple[str, ...]:
    return tuple(item.strip() for item in os.getenv(name, default).split(",") if item.strip())


def _price_limits_env() -> dict[str, float]:
    limits = {"USD": 1_000_000.0, "ARS": 1_000_000_000.0, "EUR": 1_000_000.0}
    for item in os.getenv("PRICE_MAX_BY_CURRENCY", "").split(","):
        if ":" not in item:
            continue
        currency, raw_limit = item.split(":", 1)
        try:
            limits[currency.strip().upper()] = float(raw_limit)
        except ValueError:
            continue
    return limits


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(PROJECT_ROOT / 'database' / 'retail.db').as_posix()}"
    )
    raw_data_path: Path = PROJECT_ROOT / "data" / "raw" / "products.csv"
    quality_report_path: Path = PROJECT_ROOT / "data" / "processed" / "quality_report.json"
    history_data_path: Path = PROJECT_ROOT / "data" / "raw" / "price_history.csv"
    incremental_report_path: Path = PROJECT_ROOT / "data" / "processed" / "incremental_report.json"
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()
    log_directory: Path = Path(os.getenv("LOG_DIRECTORY", str(PROJECT_ROOT / "logs")))
    log_max_bytes: int = _int_env("LOG_MAX_BYTES", 2_000_000)
    log_backup_count: int = _int_env("LOG_BACKUP_COUNT", 5)
    pipeline_max_retries: int = _int_env("PIPELINE_MAX_RETRIES", 2)
    pipeline_retry_wait_seconds: float = _float_env("PIPELINE_RETRY_WAIT_SECONDS", 1.0)
    run_stale_after_minutes: int = _int_env("RUN_STALE_AFTER_MINUTES", 1440)
    default_source: str = os.getenv("DEFAULT_SOURCE", "demo_automated")
    process_version: str = os.getenv("PROCESS_VERSION", "1.0.0")
    demo_currency: str = os.getenv("DEMO_CURRENCY", "USD").strip().upper()
    supported_currencies: tuple[str, ...] = _csv_env("SUPPORTED_CURRENCIES", "USD,ARS,EUR")
    price_max_default: float = _float_env("PRICE_MAX_DEFAULT", 1_000_000_000.0)
    price_max_by_currency: dict[str, float] = field(default_factory=_price_limits_env)
    bestbuy_enabled: bool = _bool_env("BESTBUY_ENABLED", False)
    bestbuy_api_key: str = os.getenv("BESTBUY_API_KEY", "")
    bestbuy_api_base_url: str = os.getenv("BESTBUY_API_BASE_URL", "https://api.bestbuy.com/v1").rstrip("/")
    bestbuy_currency: str = os.getenv("BESTBUY_CURRENCY", "USD").strip().upper()
    bestbuy_max_pages: int = _int_env("BESTBUY_MAX_PAGES", 2)
    bestbuy_page_size: int = _int_env("BESTBUY_PAGE_SIZE", 50)
    bestbuy_categories: tuple[str, ...] = _csv_env("BESTBUY_CATEGORIES")
    bestbuy_timeout_seconds: float = _float_env("BESTBUY_TIMEOUT_SECONDS", 15.0)
    bestbuy_max_retries: int = _int_env("BESTBUY_MAX_RETRIES", 2)

settings = Settings()
