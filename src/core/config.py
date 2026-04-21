"""
Production configuration management.
Handles .env loading, validation, and provides typed access to all settings.
"""

import os
from pathlib import Path
from typing import Optional, Literal
from dataclasses import dataclass, field
from dotenv import load_dotenv
from src.utils.logger import get_logger
from src.core.exceptions import APIKeyError

logger = get_logger(__name__)


# Load .env from project root

ENV_PATH = Path(__file__).parent.parent.parent / ".env"
load_dotenv(ENV_PATH)

@dataclass(frozen=True)
class LLMConfig:
    """LLM provider configuration."""
    provider: Literal["groq", "google", "mistral"] = "groq"
    model: str = "llama-3.3-70b-versatile"
    temperature: float = 0.7
    max_tokens: int = 2048
    timeout: int = 60

@dataclass(frozen=True)
class VisionConfig:
    """Vision model configuration."""
    provider: Literal["google"] = "google"
    model: str = "gemini-2.5-flash"
    temperature: float = 0.2
    max_tokens: int = 1024

@dataclass(frozen=True)
class VoiceConfig:
    """Voice processing configuration."""
    stt_provider: Literal["groq"] = "groq"
    tts_provider: Literal["kokoro", "system"] = "kokoro"
    tts_voice: str = "af_bella"
    tts_speed: float = 1.0
    wake_word_enabled: bool = False
    wake_word: str = "hey aether"
    microphone_device: Optional[str] = None
    sample_rate: int = 16000
    silence_threshold: int = 500
    silence_duration: float = 1.5

@dataclass(frozen=True)
class BrowserConfig:
    """Browser automation configuration."""
    headless: bool = False
    stealth_mode: bool = True
    viewport_width: int = 1280
    viewport_height: int = 720
    test_taker_delay_min: float = 0.5
    test_taker_delay_max: float = 1.5
    max_retries: int = 3

@dataclass(frozen=True)
class MemoryConfig:
    """Memory system configuration."""
    max_conversation_length: int = 20
    vector_search_k: int = 5
    embedding_model: str = "all-MiniLM-L6-v2"
    chroma_persist_dir: str = "data/chroma_db"

@dataclass(frozen=True)
class UIConfig:
    """UI configuration."""
    theme: Literal["dark", "light", "system"] = "dark"
    window_width: int = 900
    window_height: int = 700
    overlay_width: int = 400
    overlay_height: int = 500
    global_hotkey: str = "ctrl+shift+space"
    voice_hotkey: str = "ctrl+shift+v"
    always_on_top: bool = False
    start_minimized: bool = False

@dataclass(frozen=True)
class AppConfig:
    """Master application configuration."""
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    llm: LLMConfig = field(default_factory=LLMConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    ui: UIConfig = field(default_factory=UIConfig)


class ConfigManager:
    """
    Singleton configuration manager.
    Validates and provides access to all configuration.
    """
    
    _instance: Optional["ConfigManager"] = None
    _config: Optional[AppConfig] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self):
        """Load and validate all configuration."""
        logger.info("Loading configuration from .env")
        
        # Validate required API keys
        self._validate_api_keys()
        
        # Build configuration
        self._config = AppConfig(
            debug=self._get_bool("DEBUG_MODE", False),
            log_level=self._get_str("LOG_LEVEL", "INFO", 
                                    choices=["DEBUG", "INFO", "WARNING", "ERROR"]),
            
            llm=LLMConfig(
                provider=self._get_str("LLM_PROVIDER", "groq", 
                                       choices=["groq", "google", "mistral"]),
                model=self._get_str("LLM_MODEL", "llama-3.3-70b-versatile"),
                temperature=self._get_float("LLM_TEMPERATURE", 0.7),
                max_tokens=self._get_int("LLM_MAX_TOKENS", 2048),
                timeout=self._get_int("LLM_TIMEOUT", 60)
            ),
            
            vision=VisionConfig(
                provider="google",
                model=self._get_str("VISION_MODEL", "gemini-2.5-flash"),
                temperature=self._get_float("VISION_TEMPERATURE", 0.2),
                max_tokens=self._get_int("VISION_MAX_TOKENS", 1024)
            ),
            
            voice=VoiceConfig(
                stt_provider="groq",
                tts_provider=self._get_str("TTS_PROVIDER", "kokoro", 
                                           choices=["kokoro", "system"]),
                tts_voice=self._get_str("TTS_VOICE", "af_bella"),
                tts_speed=self._get_float("TTS_SPEED", 1.0),
                wake_word_enabled=self._get_bool("WAKE_WORD_ENABLED", False),
                wake_word=self._get_str("WAKE_WORD", "hey aether"),
                microphone_device=self._get_str("MICROPHONE_DEVICE", None),
                sample_rate=self._get_int("SAMPLE_RATE", 16000),
                silence_threshold=self._get_int("SILENCE_THRESHOLD", 500),
                silence_duration=self._get_float("SILENCE_DURATION", 1.5)
            ),
            
            browser=BrowserConfig(
                headless=self._get_bool("BROWSER_HEADLESS", False),
                stealth_mode=self._get_bool("BROWSER_STEALTH_MODE", True),
                viewport_width=self._get_int("BROWSER_VIEWPORT_WIDTH", 1280),
                viewport_height=self._get_int("BROWSER_VIEWPORT_HEIGHT", 720),
                test_taker_delay_min=self._get_float("TEST_TAKER_DELAY_MIN", 0.5),
                test_taker_delay_max=self._get_float("TEST_TAKER_DELAY_MAX", 1.5),
                max_retries=self._get_int("BROWSER_MAX_RETRIES", 3)
            ),
            
            memory=MemoryConfig(
                max_conversation_length=self._get_int("MEMORY_MAX_CONVERSATION_LENGTH", 20),
                vector_search_k=self._get_int("MEMORY_VECTOR_SEARCH_K", 5),
                embedding_model=self._get_str("MEMORY_EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
                chroma_persist_dir="data/chroma_db"
            ),
            
            ui=UIConfig(
                theme=self._get_str("UI_THEME", "dark", 
                                    choices=["dark", "light", "system"]),
                window_width=self._get_int("UI_WINDOW_WIDTH", 900),
                window_height=self._get_int("UI_WINDOW_HEIGHT", 700),
                overlay_width=self._get_int("UI_OVERLAY_WIDTH", 400),
                overlay_height=self._get_int("UI_OVERLAY_HEIGHT", 500),
                global_hotkey=self._get_str("GLOBAL_HOTKEY", "ctrl+shift+space"),
                voice_hotkey=self._get_str("VOICE_HOTKEY", "ctrl+shift+v"),
                always_on_top=self._get_bool("UI_ALWAYS_ON_TOP", False),
                start_minimized=self._get_bool("UI_START_MINIMIZED", False)
            )
        )
        
        logger.info(f"Configuration loaded: debug={self._config.debug}, "
                   f"llm_provider={self._config.llm.provider}")
    
    def _validate_api_keys(self):
        """Validate that required API keys are present."""
        required_keys = {
            "GROQ_API_KEY": "Groq API key is required. Get it from https://console.groq.com",
            "GOOGLE_API_KEY": "Google API key is required. Get it from https://aistudio.google.com"
        }
        
        missing = []
        for key, message in required_keys.items():
            if not os.getenv(key):
                missing.append(f"{key}: {message}")
        
        if missing:
            error_msg = "Missing required API keys:\n" + "\n".join(missing)
            logger.error(error_msg)
            raise APIKeyError(error_msg)
        
        # Store keys for easy access
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        self.mistral_api_key = os.getenv("MISTRAL_API_KEY")
        
        logger.info("All required API keys validated")
    
    def _get_str(self, key: str, default: Optional[str] = None, 
                 choices: Optional[list] = None) -> Optional[str]:
        """Get string configuration value."""
        value = os.getenv(key, default)
        if choices and value not in choices:
            logger.warning(f"{key}={value} not in {choices}, using default: {default}")
            return default
        return value
    
    def _get_int(self, key: str, default: int) -> int:
        """Get integer configuration value."""
        try:
            return int(os.getenv(key, default))
        except ValueError:
            logger.warning(f"{key} must be integer, using default: {default}")
            return default
    
    def _get_float(self, key: str, default: float) -> float:
        """Get float configuration value."""
        try:
            return float(os.getenv(key, default))
        except ValueError:
            logger.warning(f"{key} must be float, using default: {default}")
            return default
    
    def _get_bool(self, key: str, default: bool) -> bool:
        """Get boolean configuration value."""
        value = os.getenv(key, str(default)).lower()
        return value in ("true", "1", "yes", "on")
    
    @property
    def config(self) -> AppConfig:
        """Get the application configuration."""
        return self._config
    
    @property
    def api_keys(self) -> dict:
        """Get API keys dictionary."""
        return {
            "groq": self.groq_api_key,
            "google": self.google_api_key,
            "mistral": self.mistral_api_key
        }


# Global config instance
config = ConfigManager()

__all__ = ["ConfigManager", "config", "AppConfig", "LLMConfig", "VisionConfig", 
           "VoiceConfig", "BrowserConfig", "MemoryConfig", "UIConfig"]