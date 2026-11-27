import logging
import re


LOG_FORMAT = "%(asctime)s level=%(levelname)s logger=%(name)s message=%(message)s"

SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;\"]+"),
    re.compile(r"(?i)(bearer\s+)[^\s,;\"]+"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]+\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]+\b"),
)


def redact_secrets(message: str) -> str:
    """Remove common GitHub and Bearer token formats from rendered log text."""

    for pattern in SECRET_PATTERNS:
        if pattern.groups:
            message = pattern.sub(r"\1[REDACTED]", message)
        else:
            message = pattern.sub("[REDACTED]", message)
    return message


class SecretRedactionFormatter(logging.Formatter):
    """Redact the final output without mutating the shared LogRecord."""

    def format(self, record: logging.LogRecord) -> str:
        return redact_secrets(super().format(record))


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        datefmt="%Y-%m-%dT%H:%M:%S%z",
        force=True,
    )
    for handler in logging.getLogger().handlers:
        handler.setFormatter(
            SecretRedactionFormatter(
                LOG_FORMAT,
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
