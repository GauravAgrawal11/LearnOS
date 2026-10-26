import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

SENSITIVE_PATTERNS = [
    re.compile(r"(?i)(bearer\s+)([A-Za-z0-9_\-\.]+)"),
    re.compile(r"(?i)(api[_-]?key|password|bearer|secret|token|authorization)\s*[:=]\s*['\"]?([^'\"\s,;]+)"),
]


def mask_sensitive_data(text: str) -> str:
    """Masks API keys, tokens, and passwords in log messages."""
    res = text
    for pattern in SENSITIVE_PATTERNS:
        res = pattern.sub(r"\1=***REDACTED***", res)
    return res


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as structured JSON with sensitive data masking."""

    def format(self, record: logging.LogRecord) -> str:
        raw_msg = record.getMessage()
        masked_msg = mask_sensitive_data(raw_msg)
        log_data: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": masked_msg,
        }

        # Include exception information if present
        if record.exc_info:
            log_data["exception"] = mask_sensitive_data(self.formatException(record.exc_info))

        # Include extra context attributes attached to record
        extra_keys = {
            k: v
            for k, v in record.__dict__.items()
            if k
            not in {
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
                "message",
            }
        }
        if extra_keys:
            log_data["context"] = extra_keys

        return json.dumps(log_data)


def setup_logging(app_env: str = "development", debug: bool = True) -> None:
    """Configures application-wide structured logging."""
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if debug else logging.INFO)

    # Clear existing handlers
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    if app_env == "production":
        handler.setFormatter(StructuredJsonFormatter())
    else:
        # Development human-readable structured format
        dev_format = "[%(asctime)s] %(levelname)-7s %(name)s - %(message)s"
        handler.setFormatter(logging.Formatter(dev_format, datefmt="%Y-%m-%d %H:%M:%S"))

    root_logger.addHandler(handler)

    # Silence overly verbose external loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Convenience helper to obtain a named logger."""
    return logging.getLogger(name)
