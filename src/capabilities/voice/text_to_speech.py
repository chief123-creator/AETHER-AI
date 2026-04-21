"""
Text-to-Speech using Kokoro (local) with fallback to Windows TTS.
Production implementation with async support.
"""

import asyncio
import io
import wave
from pathlib import Path
from typing import Optional, Literal
import numpy as np

from src.utils.logger import get_logger
from src.core.config import config

logger = get_logger(__name__)


class KokoroTTS:
    """
    Kokoro Text-to-Speech engine.
    
    Features:
    - Local inference (no API calls)
    - Multiple natural-sounding voices
    - Adjustable speed
    - Falls back to Windows TTS if model not available
    """
    
    VOICES = {
        "af_bella": "American Female - Bella",
        "af_nicole": "American Female - Nicole", 
        "am_adam": "American Male - Adam",
        "am_michael": "American Male - Michael"
    }
    
    def __init__(self):
        self.model = None
        self.voice = config.config.voice.tts_voice
        self.speed = config.config.voice.tts_speed
        self.sample_rate = 24000
        
        self._model_loaded = False
        self._use_fallback = False
        
        # Try to load Kokoro model
        self._load_model()
        
        logger.info(f"KokoroTTS initialized: voice={self.voice}, "
                   f"loaded={self._model_loaded}, fallback={self._use_fallback}")
    
    def _load_model(self):
        """
        Load Kokoro model from local files.
        """
        try:
            # Check if we should use kokoro
            if config.config.voice.tts_provider != "kokoro":
                self._use_fallback = True
                return
            
            # Import kokoro (may fail if not installed)
            try:
                from kokoro import KPipeline
            except ImportError:
                logger.warning("Kokoro not installed. Run: pip install kokoro>=0.2.0")
                self._use_fallback = True
                return
            
            # Find model files
            project_root = Path(__file__).parent.parent.parent.parent
            models_dir = project_root / "models" / "kokoro"
            model_path = models_dir / "kokoro-v0_2.pth"
            
            if not model_path.exists():
                logger.warning(f"Kokoro model not found at {model_path}")
                logger.info("Run: python scripts/download_kokoro_model.py")
                self._use_fallback = True
                return
            
            # Load pipeline
            self.pipeline = KPipeline(
                model_path=str(model_path),
                voice_path=str(models_dir / "voices"),
                device="cpu"  # CPU is fine for TTS
            )
            
            self._model_loaded = True
            logger.info("Kokoro model loaded successfully")
            
        except Exception as e:
            logger.warning(f"Failed to load Kokoro model ({type(e).__name__}): {e}")
            logger.info("Using Windows TTS fallback instead")
            self._use_fallback = True
    
    async def speak(self, text: str) -> Optional[bytes]:
        """
        Convert text to speech.
        
        Args:
            text: Text to speak
            
        Returns:
            Audio data as WAV bytes, or None if failed
        """
        if not text.strip():
            return None
        
        try:
            if self._model_loaded:
                return await self._speak_kokoro(text)
            else:
                return await self._speak_fallback(text)
                
        except Exception as e:
            logger.error(f"TTS failed: {e}")
            return await self._speak_fallback(text)
    
    async def _speak_kokoro(self, text: str) -> Optional[bytes]:
        """
        Generate speech using Kokoro.
        """
        loop = asyncio.get_event_loop()
        
        def _generate():
            audio_chunks = []
            
            for chunk in self.pipeline(
                text,
                voice=self.voice,
                speed=self.speed
            ):
                audio_chunks.append(chunk.audio)
            
            if not audio_chunks:
                return None
            
            # Concatenate audio
            full_audio = np.concatenate(audio_chunks)
            
            # Convert to WAV bytes
            buffer = io.BytesIO()
            with wave.open(buffer, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.sample_rate)
                wf.writeframes((full_audio * 32767).astype(np.int16).tobytes())
            
            return buffer.getvalue()
        
        return await loop.run_in_executor(None, _generate)
    
    async def _speak_fallback(self, text: str) -> Optional[bytes]:
        """
        Fallback to Windows SAPI TTS.
        """
        try:
            import pyttsx3
            
            loop = asyncio.get_event_loop()
            
            def _generate():
                engine = pyttsx3.init()
                
                # Set voice
                voices = engine.getProperty('voices')
                if self.voice.startswith('af_'):
                    # Try to find female voice
                    for voice in voices:
                        if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                            engine.setProperty('voice', voice.id)
                            break
                else:
                    # Try to find male voice
                    for voice in voices:
                        if 'male' in voice.name.lower() or 'david' in voice.name.lower():
                            engine.setProperty('voice', voice.id)
                            break
                
                # Set rate
                rate = engine.getProperty('rate')
                engine.setProperty('rate', int(rate * self.speed))
                
                # Save to temp file
                temp_file = Path("temp_tts.wav")
                engine.save_to_file(text, str(temp_file))
                engine.runAndWait()
                
                # Read back
                with open(temp_file, 'rb') as f:
                    data = f.read()
                
                temp_file.unlink()
                return data
            
            return await loop.run_in_executor(None, _generate)
            
        except Exception as e:
            logger.error(f"Fallback TTS failed: {e}")
            return None
    
    def set_voice(self, voice: str):
        """
        Change TTS voice.
        
        Args:
            voice: Voice name (e.g., 'af_bella', 'am_adam')
        """
        if voice in self.VOICES:
            self.voice = voice
            logger.info(f"Voice changed to: {voice}")
        else:
            logger.warning(f"Unknown voice: {voice}. Available: {list(self.VOICES.keys())}")
    
    def set_speed(self, speed: float):
        """
        Adjust speech speed.
        
        Args:
            speed: Speed multiplier (0.5 to 2.0)
        """
        self.speed = max(0.5, min(2.0, speed))
        logger.info(f"Speed changed to: {self.speed}")
    
    def get_available_voices(self) -> dict:
        """Get list of available voices."""
        return self.VOICES.copy()


__all__ = ["KokoroTTS"]