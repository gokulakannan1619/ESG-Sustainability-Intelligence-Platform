from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime


class SensitiveSafeJsonFormatter(logging.Formatter):
    """Structured JSON formatter that avoids leaking credentials or bearer tokens."""

    REDACTED_KEYS = ("password", "secret", "token", "api_key", "authorization")

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        for key in self.REDACTED_KEYS:
            if key in message.lower():
                # Guard against accidental secret echo in raw log strings
                message = message.replace(key, f"{key}_redacted")

        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root structured logging for the Flask backend."""
    root = logging.getLogger()
    root.setLevel(level)
    if not root.handlers:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(SensitiveSafeJsonFormatter())
        root.addHandler(stream_handler)
    else:
        for handler in root.handlers:
            handler.setFormatter(SensitiveSafeJsonFormatter())
