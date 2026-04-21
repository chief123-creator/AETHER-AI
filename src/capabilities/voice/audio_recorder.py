"""
Production audio recording with Voice Activity Detection (VAD).
Handles microphone input, silence detection, and audio chunking.
"""

import asyncio
import queue
import threading
from typing import Optional, Callable, List
from dataclasses import dataclass
import numpy as np

import pyaudio
import wave
from pathlib import Path

from src.utils.logger import get_logger
from src.core.config import config

logger = get_logger(__name__)


@dataclass
class AudioChunk:
    """Represents a chunk of recorded audio."""
    data: bytes
    sample_rate: int
    sample_width: int
    channels: int
    duration: float  # in seconds
    
    def save(self, filepath: Path):
        """Save audio chunk to WAV file."""
        with wave.open(str(filepath), 'wb') as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(self.sample_width)
            wf.setframerate(self.sample_rate)
            wf.writeframes(self.data)
            
    def to_numpy(self) -> np.ndarray:
        """Convert audio data to numpy array."""
        dtype = np.int16 if self.sample_width == 2 else np.int8
        return np.frombuffer(self.data, dtype=dtype)
    
    @property
    def rms(self) -> float:
        """Calculate RMS (loudness) of the audio."""
        audio_np = self.to_numpy().astype(np.float32)
        return float(np.sqrt(np.mean(audio_np ** 2)))


class AudioRecorder:
    """
    Production audio recorder with Voice Activity Detection.
    
    Features:
    - Non-blocking async recording
    - Silence detection for auto-stop
    - Configurable sample rate and chunk size
    - Thread-safe audio queue
    """
    
    def __init__(self):
        self.audio = pyaudio.PyAudio()
        self._recording = False
        self._stream: Optional[pyaudio.Stream] = None
        self._audio_queue: queue.Queue = queue.Queue()
        self._record_thread: Optional[threading.Thread] = None
        
        # Configuration
        self.sample_rate = config.config.voice.sample_rate
        self.chunk_size = 1024
        self.channels = 1
        self.sample_width = 2  # 16-bit
        
        # VAD settings
        self.silence_threshold = config.config.voice.silence_threshold
        self.silence_duration = config.config.voice.silence_duration
        self.silence_chunks = int(self.silence_duration * self.sample_rate / self.chunk_size)
        
        # Callbacks
        self.on_speech_start: Optional[Callable] = None
        self.on_speech_end: Optional[Callable] = None
        self.on_silence_detected: Optional[Callable] = None
        
        logger.info(f"AudioRecorder initialized: {self.sample_rate}Hz, "
                   f"threshold={self.silence_threshold}, "
                   f"silence_duration={self.silence_duration}s")
    
    def list_devices(self) -> List[dict]:
        """List available audio input devices."""
        devices = []
        for i in range(self.audio.get_device_count()):
            device_info = self.audio.get_device_info_by_index(i)
            if device_info['maxInputChannels'] > 0:
                devices.append({
                    'index': i,
                    'name': device_info['name'],
                    'channels': device_info['maxInputChannels'],
                    'default_samplerate': device_info['defaultSampleRate']
                })
        return devices
    
    def _get_input_device_index(self) -> Optional[int]:
        """Get the input device index based on config."""
        device_name = config.config.voice.microphone_device
        if not device_name or device_name == "default":
            return None  # Use system default
        
        for device in self.list_devices():
            if device_name.lower() in device['name'].lower():
                logger.info(f"Using microphone: {device['name']}")
                return device['index']
        
        logger.warning(f"Microphone '{device_name}' not found, using default")
        return None
    
    def _record_loop(self):
        """Background recording thread."""
        frames: List[bytes] = []
        silent_chunks = 0
        speech_started = False
        
        logger.debug("Recording thread started")
        
        while self._recording:
            try:
                data = self._stream.read(self.chunk_size, exception_on_overflow=False)
                self._audio_queue.put(data)
                
                # Voice Activity Detection
                chunk = AudioChunk(
                    data=data,
                    sample_rate=self.sample_rate,
                    sample_width=self.sample_width,
                    channels=self.channels,
                    duration=self.chunk_size / self.sample_rate
                )
                
                rms = chunk.rms
                is_speech = rms > self.silence_threshold
                
                if is_speech:
                    if not speech_started:
                        speech_started = True
                        logger.debug(f"Speech detected (RMS: {rms:.2f})")
                        if self.on_speech_start:
                            self.on_speech_start()
                    silent_chunks = 0
                    frames.append(data)
                else:
                    if speech_started:
                        silent_chunks += 1
                        frames.append(data)
                        
                        if silent_chunks >= self.silence_chunks:
                            logger.debug(f"Silence detected after {self.silence_duration}s")
                            if self.on_silence_detected:
                                self.on_silence_detected()
                            break
                            
            except Exception as e:
                logger.error(f"Recording error: {e}")
                break
        
        # Save recorded audio
        self._last_recording = b''.join(frames)
        
        if self.on_speech_end:
            self.on_speech_end()
            
        logger.debug(f"Recording stopped: {len(frames)} frames, "
                    f"{len(self._last_recording) / (self.sample_rate * self.sample_width):.2f}s")
    
    async def start_recording(self) -> None:
        """Start recording audio."""
        if self._recording:
            logger.warning("Recording already in progress")
            return
        
        self._recording = True
        self._audio_queue = queue.Queue()
        
        device_index = self._get_input_device_index()
        
        self._stream = self.audio.open(
            format=pyaudio.paInt16,
            channels=self.channels,
            rate=self.sample_rate,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=self.chunk_size
        )
        
        self._record_thread = threading.Thread(target=self._record_loop)
        self._record_thread.start()
        
        logger.info("Recording started")
    
    async def stop_recording(self) -> AudioChunk:
        """Stop recording and return the recorded audio."""
        self._recording = False
        
        if self._record_thread:
            self._record_thread.join(timeout=2.0)
        
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None
        
        logger.info("Recording stopped")
        
        if hasattr(self, '_last_recording') and self._last_recording:
            return AudioChunk(
                data=self._last_recording,
                sample_rate=self.sample_rate,
                sample_width=self.sample_width,
                channels=self.channels,
                duration=len(self._last_recording) / (self.sample_rate * self.sample_width)
            )
        
        return AudioChunk(
            data=b'',
            sample_rate=self.sample_rate,
            sample_width=self.sample_width,
            channels=self.channels,
            duration=0.0
        )
    
    async def record_until_silence(self, max_duration: float = 30.0) -> AudioChunk:
        """
        Record until silence is detected or max duration reached.
        
        Args:
            max_duration: Maximum recording duration in seconds
            
        Returns:
            Recorded audio chunk
        """
        await self.start_recording()
        
        # Wait for recording to finish (triggered by silence)
        start_time = asyncio.get_event_loop().time()
        
        while self._recording:
            await asyncio.sleep(0.1)
            
            # Check max duration
            if asyncio.get_event_loop().time() - start_time > max_duration:
                logger.info(f"Max recording duration ({max_duration}s) reached")
                break
        
        return await self.stop_recording()
    
    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self._recording
    
    def close(self):
        """Clean up resources."""
        if self._recording:
            self._recording = False
            
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            
        self.audio.terminate()
        logger.info("AudioRecorder closed")
    
    def __del__(self):
        """Destructor to ensure cleanup."""
        try:
            self.close()
        except:
            pass


__all__ = ["AudioRecorder", "AudioChunk"]