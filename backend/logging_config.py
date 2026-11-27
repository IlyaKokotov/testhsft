import logging
import re


LOG_FORMAT = (
    "%(asctime)s level=%(levelname)s logger=%(name)s message=\"%(message)s\""
)

SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;\"]+"),
    re.compile(r"(?i)(bearer\s+)[^\s,;\"]+"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]+\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]+\b"),
)


class SecretRedactionFilter(logging.Filter):
    """Remove common GitHub and Bearer token formats before a record is emitted."""

    def filter(self, record):
        message = record.getMessage()
        for pattern in SECRET_PATTERNS:
            if pattern.groups:
                message = pattern.sub(r"\1[REDACTED]", message)
            else:
                message = pattern.sub("[REDACTED]", message)

        record.msg = message
        record.args = ()
        return True


def configure_logging(level):
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        datefmt="%Y-%m-%dT%H:%M:%S%z",
        force=True,
    )
    redaction_filter = SecretRedactionFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(redaction_filter)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
