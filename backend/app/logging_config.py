"""Structured JSON logging with per-ticket trace_id propagation."""

import contextvars
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict

trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON including trace_id."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "trace_id": getattr(record, "trace_id", None) or trace_id_var.get(),
            "message": record.getMessage(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload.update(extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logger with structured JSON formatting."""
    root = logging.getLogger()
    if getattr(root, "_mini_dodge_configured", False):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    root.handlers = [handler]
    root.setLevel(level)
    root._mini_dodge_configured = True  # type: ignore[attr-defined]


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(name)
