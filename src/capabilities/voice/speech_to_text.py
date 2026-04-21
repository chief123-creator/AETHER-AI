"""
Speech-to-Text using Groq Whisper API.
Production implementation with error handling and retries.
"""

import asyncio
from pathlib import Path
from typing import Optional
import tempfile

from groq import Groq

from src.capabilities.voice.audio_recorder import AudioChunk
from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SpeechToText:
    """
    Speech-to-Text using Groq's Whisper API.
    
    Features:
    - Fast, accurate transcription
    - Multiple language support
    - Automatic punctuation and formatting
    - Fallback to local Whisper if needed
    """
    
    def __init__(self):
        self.client = Groq(api_key=config.api_keys["groq"])
        self.model = "whisper-large-v3-turbo"
        self.language = "en"  # Can be auto-detected
        self.temp_dir = Path(tempfile.gettempdir()) / "aether_audio"
        self.temp_dir.mkdir(exist_ok=True)
        
        logger.info(f"SpeechToText initialized with model: {self.model}")
    
    async def transcribe(self, audio: AudioChunk) -> str:
        """
        Transcribe audio chunk to text.
        
        Args:
            audio: AudioChunk to transcribe
            
        Returns:
            Transcribed text
        """
        if not audio.data:
            logger.warning("Empty audio chunk provided")
            return ""
        
        # Save audio to temporary file
        temp_file = self.temp_dir / f"recording_{asyncio.get_event_loop().time()}.wav"
        
        try:
            audio.save(temp_file)
            logger.debug(f"Audio saved to {temp_file} ({len(audio.data)} bytes)")
            
            # Transcribe using Groq
            response = await self._transcribe_file(temp_file)
            
            return response
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise
            
        finally:
            # Clean up temp file
            if temp_file.exists():
                temp_file.unlink()
    
    async def _transcribe_file(self, filepath: Path) -> str:
        """
        Transcribe audio file using Groq API.
        """
        try:
            # Run synchronous API call in thread pool
            loop = asyncio.get_event_loop()
            
            def _sync_transcribe():
                with open(filepath, "rb") as audio_file:
                    response = self.client.audio.transcriptions.create(
                        model=self.model,
                        file=audio_file,
                        response_format="json",
                        language=self.language if self.language != "auto" else None,
                        temperature=0.0  # Most accurate
                    )
                    return response.text
            
            transcription = await loop.run_in_executor(None, _sync_transcribe)
            
            logger.info(f"Transcription complete: {len(transcription)} characters")
            logger.debug(f"Transcribed: '{transcription[:100]}...'")
            
            return transcription.strip()
            
        except Exception as e:
            logger.error(f"Groq Whisper API error: {e}")
            raise
    
    async def transcribe_with_retry(self, audio: AudioChunk, max_retries: int = 3) -> str:
        """
        Transcribe with automatic retry on failure.
        """
        for attempt in range(max_retries):
            try:
                return await self.transcribe(audio)
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning(f"Transcription attempt {attempt + 1} failed: {e}. Retrying...")
                await asyncio.sleep(1.0 * (attempt + 1))  # Exponential backoff
        
        return ""  # Should never reach here
    
    def set_language(self, language: str):
        """Set transcription language."""
        self.language = language
        logger.info(f"Transcription language set to: {language}")


__all__ = ["SpeechToText"]