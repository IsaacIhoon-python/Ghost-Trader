import logging
from pathlib import Path


def setup_logger(
    name: str,
    log_file: str,
    level: str = "INFO"
) -> logging.Logger:

    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    Path(log_file).parent.mkdir(
        parents=True,
        exist_ok=True
    )

    logger.setLevel(
        getattr(logging, level.upper())
    )

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    file_handler = logging.FileHandler(
        log_file
    )

    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()

    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger