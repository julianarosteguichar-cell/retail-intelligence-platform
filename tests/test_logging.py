import json
import logging

from retail_intelligence.logging_config import configure_logging, log_event


def test_structured_log_is_written_without_secrets(tmp_path):
    logger = configure_logging(tmp_path, "DEBUG", max_bytes=10_000, backup_count=1)
    log_event(logger, logging.INFO, "test_event", "Connected to mysql://user:super-secret@localhost/db",
              "run-1", password="super-secret", token="token-value", records=4)
    for handler in logger.handlers:
        handler.flush()
    payload = json.loads((tmp_path / "pipeline.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    serialized = json.dumps(payload)
    assert payload["event"] == "test_event"
    assert payload["run_id"] == "run-1"
    assert payload["context"]["records"] == 4
    assert "super-secret" not in serialized
    assert "token-value" not in serialized
    assert "[REDACTED]" in serialized


def test_sanitize_redacts_all_api_key_spellings_and_urls():
    from retail_intelligence.logging_config import sanitize
    values = {
        "apiKey": "one", "apikey": "two", "api_key": "three", "API_KEY": "four",
        "url": "https://example.invalid/products?apiKey=five&format=json",
    }
    safe = sanitize(values)
    assert all(safe[key] == "[REDACTED]" for key in ("apiKey", "apikey", "api_key", "API_KEY"))
    assert "five" not in safe["url"]
