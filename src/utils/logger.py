"""
Production logging configuration using loguru.
Handles file rotation, formatting, and different log levels.
"""

import sys
from pathlib import Path
from loguru import logger

# Get project root (4 levels up from this file)
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
LOGS_PATH = PROJECT_ROOT / "data" / "logs"
LOGS_PATH.mkdir(parents=True, exist_ok=True)

APP_NAME = "Aether"

# Remove default handler
logger.remove()

# Console handler - Colored output for development
logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="DEBUG",
    colorize=True
)

# File handler - All logs (rotates at 10MB, keeps 7 days)
logger.add(
    LOGS_PATH / f"{APP_NAME.lower()}_{{time:YYYY-MM-DD}}.log",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
    level="DEBUG",
    rotation="10 MB",
    retention="7 days",
    compression="zip",
    enqueue=True  # Thread-safe
)

# Error file handler - Only ERROR and above
logger.add(
    LOGS_PATH / f"{APP_NAME.lower()}_error_{{time:YYYY-MM-DD}}.log",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
    level="ERROR",
    rotation="5 MB",
    retention="30 days",
    enqueue=True
)

def get_logger(name: str):
    """
    Get a logger instance with the given name.
    
    Args:
        name: Usually __name__ from the calling module
        
    Returns:
        Logger instance with context binding
    """
    return logger.bind(name=name)

__all__ = ["logger", "get_logger"]