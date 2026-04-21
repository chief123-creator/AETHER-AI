"""
Audio playback for TTS output.
Non-blocking async playback.
"""

import asyncio
import io
import wave
import threading
from typing import Optional
import queue

import pyaudio

from src.utils.logger import get_logger

logger = get_logger(__name__)


class AudioPlayer:
    """
    Async audio player for TTS output.
    
    Features:
    - Non-blocking playback
    - Queue for sequential playback
    - Stop/clear capability
    """
    
    def __init__(self):
        self.audio = pyaudio.PyAudio()
        self._play_queue: queue.Queue = queue.Queue()
        self._play_thread: Optional[threading.Thread] = None
        self._playing = False
        self._stop_requested = False
        
        logger.info("AudioPlayer initialized")
    
    async def play(self, audio_data: bytes) -> bool:
        """
        Play audio data.
        
        Args:
            audio_data: WAV audio bytes
            
        Returns:
            True if playback started successfully
        """
        if not audio_data:
            return False
        
        self._play_queue.put(audio_data)
        
        if not self._playing:
            self._start_playback_thread()
        
        return True
    
    def _start_playback_thread(self):
        """Start background playback thread."""
        self._playing = True
        self._stop_requested = False
        self._play_thread = threading.Thread(target=self._playback_loop)
        self._play_thread.start()
        logger.debug("Playback thread started")
    
    def _playback_loop(self):
        """Background playback loop."""
        while self._playing and not self._stop_requested:
            try:
                audio_data = self._play_queue.get(timeout=0.5)
                self._play_audio(audio_data)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Playback error: {e}")
        
        self._playing = False
        logger.debug("Playback thread stopped")
    
    def _play_audio(self, audio_data: bytes):
        """
        Play audio data using PyAudio.
        """
        try:
            # Parse WAV data
            buffer = io.BytesIO(audio_data)
            
            with wave.open(buffer, 'rb') as wf:
                # Open stream
                stream = self.audio.open(
                    format=self.audio.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True
                )
                
                # Read and play in chunks
                chunk_size = 1024
                data = wf.readframes(chunk_size)
                
                while data and not self._stop_requested:
                    stream.write(data)
                    data = wf.readframes(chunk_size)
                
                stream.stop_stream()
                stream.close()
                
        except Exception as e:
            logger.error(f"Audio playback failed: {e}")
    
    def stop(self):
        """Stop current playback."""
        self._stop_requested = True
        self._clear_queue()
        logger.debug("Playback stopped")
    
    def _clear_queue(self):
        """Clear the playback queue."""
        while not self._play_queue.empty():
            try:
                self._play_queue.get_nowait()
            except queue.Empty:
                break
    
    def is_playing(self) -> bool:
        """Check if audio is currently playing."""
        return self._playing and not self._play_queue.empty()
    
    def close(self):
        """Clean up resources."""
        self.stop()
        self._playing = False
        
        if self._play_thread:
            self._play_thread.join(timeout=1.0)
        
        self.audio.terminate()
        logger.info("AudioPlayer closed")


__all__ = ["AudioPlayer"]