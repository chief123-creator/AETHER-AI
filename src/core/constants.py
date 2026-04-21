"""Application-wide constants."""

from pathlib import Path

# Get project root (4 levels up from this file)
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent

# App Info
APP_NAME = "Aether"
APP_VERSION = "0.1.0"
APP_AUTHOR = "Your Name"
APP_DESCRIPTION = "Personal AI Desktop Assistant"

# File Paths (relative to project root)
MODELS_DIR = str(PROJECT_ROOT / "models")
DATA_DIR = str(PROJECT_ROOT / "data")
LOGS_DIR = str(PROJECT_ROOT / "data" / "logs")
NOTES_DIR = str(PROJECT_ROOT / "data" / "notes")

# API Limits (free tiers)
GROQ_DAILY_LIMIT = 1000
GOOGLE_VISION_DAILY_LIMIT = 250

# UI Settings
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 700
OVERLAY_WIDTH = 400
OVERLAY_HEIGHT = 500
CHAT_MAX_MESSAGES = 100

# Voice Settings
SAMPLE_RATE = 16000
CHUNK_SIZE = 1024
SILENCE_THRESHOLD = 500
SILENCE_DURATION = 1.5

# Browser Settings
BROWSER_VIEWPORT_WIDTH = 1280
BROWSER_VIEWPORT_HEIGHT = 720