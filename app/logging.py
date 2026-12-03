import sys

from loguru import logger

from app.config import get_settings


def setup_logging() -> None:
    settings = get_settings()
    logger.remove()
    logger.add(
        sys.stdout,
        level="INFO",
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
        ),
        enqueue=True,
        backtrace=settings.environment == "dev",
        diagnose=settings.environment == "dev",
    )


__all__ = ["logger", "setup_logging"]
