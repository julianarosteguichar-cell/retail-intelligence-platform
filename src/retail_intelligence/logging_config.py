"""Central structured logging with rotation and sensitive-value redaction."""

from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re
from typing import Any

from retail_intelligence.config import settings

SENSITIVE_MARKERS = ("password", "passwd", "token", "secret", "api_key", "apikey", "authorization", "database_url")


def sanitize(value: Any, key: str = "") -> Any:
    if any(marker in key.lower() for marker in SENSITIVE_MARKERS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(item_key): sanitize(item_value, str(item_key)) for item_key, item_value in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(item) for item in value]
    if isinstance(value, str):
        value = re.sub(r"(://[^:/\s]+:)[^@/\s]+(@)", r"\1[REDACTED]\2", value)
        value = re.sub(r"(?i)\b(password|token|secret|api_?key|authorization)=([^\s&,;]+)", r"\1=[REDACTED]", value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "module": record.name,
            "event": getattr(record, "event", "log"),
            "run_id": getattr(record, "run_id", None),
            "message": record.getMessage(),
        }
        context = getattr(record, "context", None)
        if context:
            payload["context"] = sanitize(context)
        if record.exc_info:
            payload["traceback"] = self.formatException(record.exc_info)
        return json.dumps(sanitize(payload), ensure_ascii=False, default=str)


def configure_logging(
    directory: Path | None = None,
    level: str | None = None,
    max_bytes: int | None = None,
    backup_count: int | None = None,
) -> logging.Logger:
    log_dir = directory or settings.log_directory
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("retail_intelligence")
    logger.setLevel(getattr(logging, (level or settings.log_level).upper(), logging.INFO))
    logger.propagate = False
    target = str((log_dir / "pipeline.jsonl").resolve())
    if not any(isinstance(handler, RotatingFileHandler) and handler.baseFilename == target for handler in logger.handlers):
        handler = RotatingFileHandler(
            target, maxBytes=max_bytes or settings.log_max_bytes,
            backupCount=settings.log_backup_count if backup_count is None else backup_count,
            encoding="utf-8",
        )
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    return logger


def log_event(logger: logging.Logger, level: int, event: str, message: str, run_id: str | None = None, **context: Any) -> None:
    logger.log(level, message, extra={"event": event, "run_id": run_id, "context": sanitize(context)})
