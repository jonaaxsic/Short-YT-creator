"""Logging ligero a stdout y a un archivo rotativo dentro de work/."""
import logging
import logging.handlers
import os

from . import config

_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def get_logger():
    logger = logging.getLogger("shorts")
    if logger.handlers:
        return logger
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    formatter = logging.Formatter(_FORMAT)

    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    logger.addHandler(stream)

    try:
        handler = logging.handlers.RotatingFileHandler(
            config.WORK / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    except Exception:
        pass  # sin disco escribible seguimos teniendo stdout
    return logger
