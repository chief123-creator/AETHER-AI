"""
Voice pipeline manager.
Orchestrates STT → LLM → TTS flow.
"""

import asyncio
from typing import Optional, Callable
from enum import Enum

from src.capabilities.voice.audio_recorder import AudioRecorder, AudioChunk
from src.capabilities.voice.speech_to_text import SpeechToText
from src.capabilities.voice.text_to_speech import KokoroTTS
from src.capabilities.voice.audio_player import AudioPlayer
from src.tools.llm.factory import LLMFactory
from src.tools.llm.base import Message, MessageRole
from src.utils.logger import get_logger

logger = get_logger(__name__)


class VoiceState(Enum):
    """Voice pipeline states."""
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    ERROR = "error"


class VoiceManager:
    """
    Voice pipeline manager.
    
    Handles complete voice conversation flow:
    1. Record user speech
    2. Transcribe to text
    3. Send to LLM for response
    4. Convert response to speech
    5. Play audio response
    """
    
    def __init__(self):
        self.recorder = AudioRecorder()
        self.stt = SpeechToText()
        self.tts = KokoroTTS()
        self.player = AudioPlayer()
        self.llm = LLMFactory.get_default()
        
        self.state = VoiceState.IDLE
        self.conversation_history: list[Message] = []
        
        # Callbacks
        self.on_state_change: Optional[Callable[[VoiceState], None]] = None
        self.on_transcription: Optional[Callable[[str], None]] = None
        self.on_response: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        
        logger.info("VoiceManager initialized")
    
    def _set_state(self, state: VoiceState):
        """Update state and trigger callback."""
        self.state = state
        logger.debug(f"Voice state: {state.value}")
        
        if self.on_state_change:
            self.on_state_change(state)
    
    async def listen_and_respond(self, max_duration: float = 10.0) -> Optional[str]:
        """
        Complete voice interaction pipeline.
        
        Args:
            max_duration: Maximum recording duration
            
        Returns:
            Assistant's text response, or None if failed
        """
        try:
            # Step 1: Record
            self._set_state(VoiceState.LISTENING)
            audio = await self.recorder.record_until_silence(max_duration)
            
            if not audio.data:
                logger.warning("No audio recorded")
                self._set_state(VoiceState.IDLE)
                return None
            
            # Step 2: Transcribe
            self._set_state(VoiceState.PROCESSING)
            transcription = await self.stt.transcribe_with_retry(audio)
            
            if not transcription:
                error_msg = "Could not transcribe audio"
                logger.warning(error_msg)
                if self.on_error:
                    self.on_error(error_msg)
                self._set_state(VoiceState.IDLE)
                return None
            
            logger.info(f"Transcribed: '{transcription}'")
            
            if self.on_transcription:
                self.on_transcription(transcription)
            
            # Step 3: Get LLM response
            self.conversation_history.append(
                Message(role=MessageRole.USER, content=transcription)
            )
            
            response = await self.llm.generate(
                messages=self.conversation_history,
                temperature=0.7,
                max_tokens=1024
            )
            
            response_text = response.content
            
            self.conversation_history.append(
                Message(role=MessageRole.ASSISTANT, content=response_text)
            )
            
            logger.info(f"Response: '{response_text[:100]}...'")
            
            if self.on_response:
                self.on_response(response_text)
            
            # Step 4: Speak response
            self._set_state(VoiceState.SPEAKING)
            
            audio_data = await self.tts.speak(response_text)
            
            if audio_data:
                await self.player.play(audio_data)
                
                # Wait for playback to finish
                while self.player.is_playing():
                    await asyncio.sleep(0.1)
            
            self._set_state(VoiceState.IDLE)
            return response_text
            
        except Exception as e:
            error_msg = f"Voice pipeline error: {e}"
            logger.error(error_msg)
            
            if self.on_error:
                self.on_error(error_msg)
            
            self._set_state(VoiceState.ERROR)
            await asyncio.sleep(1.0)
            self._set_state(VoiceState.IDLE)
            
            return None
    
    async def speak(self, text: str):
        """
        Speak text without recording.
        
        Args:
            text: Text to speak
        """
        self._set_state(VoiceState.SPEAKING)
        
        audio_data = await self.tts.speak(text)
        
        if audio_data:
            await self.player.play(audio_data)
            
            while self.player.is_playing():
                await asyncio.sleep(0.1)
        
        self._set_state(VoiceState.IDLE)
    
    def stop(self):
        """Stop current voice operation."""
        self.player.stop()
        self._set_state(VoiceState.IDLE)
        logger.info("Voice operation stopped")
    
    def clear_history(self):
        """Clear conversation history."""
        self.conversation_history.clear()
        logger.info("Conversation history cleared")
    
    def close(self):
        """Clean up resources."""
        self.recorder.close()
        self.player.close()
        logger.info("VoiceManager closed")


__all__ = ["VoiceManager", "VoiceState"]