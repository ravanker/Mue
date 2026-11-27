
"""Application logging configuration."""

import logging

from logging.handlers import RotatingFileHandler
from pathlib import Path


LOG_DIR = (
    Path(__file__).resolve().parents[2]
    / "logs"
)


def configure_logging():
    logger = logging.getLogger("day_planner")

    if logger.handlers:
        return

    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    logger.addHandler(console)

    try:
        LOG_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        file_handler = RotatingFileHandler(
            LOG_DIR / "mue.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )

        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    except OSError:
        logger.warning(
            "File logging is unavailable",
            exc_info=True,
        )
