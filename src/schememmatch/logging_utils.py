"""Logging setup — one rotating log file per module/notebook run."""
from __future__ import annotations

import logging
from pathlib import Path

from .config import LOGS_DIR


def get_logger(name: str) -> logging.Logger:
    """Return a logger that writes to logs/<name>.log AND stdout.

    Safe to call repeatedly: handlers are added only once per logger name.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(Path(LOGS_DIR) / f"{name}.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    logger.propagate = False
    return logger
