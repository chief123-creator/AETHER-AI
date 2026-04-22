"""
Media playback control using virtual key presses.
Works with any media player (Spotify, YouTube, VLC, etc.)
"""

import asyncio
import ctypes
from ctypes import wintypes
import time

from src.utils.logger import get_logger

logger = get_logger(__name__)


# Windows API constants
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_VOLUME_UP = 0xAF
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_MUTE = 0xAD

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002


class MediaController:
    """
    Media playback controller using virtual keys.
    
    Features:
    - Play/Pause
    - Next/Previous track
    - Stop
    - Volume control via media keys
    """
    
    def __init__(self):
        self.user32 = ctypes.windll.user32
        logger.info("MediaController initialized")
    
    def _send_media_key(self, key_code: int):
        """
        Send a media key press.
        
        Args:
            key_code: Virtual key code
        """
        # Key down
        self.user32.keybd_event(key_code, 0, KEYEVENTF_EXTENDEDKEY, 0)
        time.sleep(0.05)
        # Key up
        self.user32.keybd_event(key_code, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)
    
    def play_pause(self):
        """Toggle play/pause."""
        self._send_media_key(VK_MEDIA_PLAY_PAUSE)
        logger.debug("Media: Play/Pause")
    
    def next_track(self):
        """Skip to next track."""
        self._send_media_key(VK_MEDIA_NEXT_TRACK)
        logger.debug("Media: Next track")
    
    def previous_track(self):
        """Go to previous track."""
        self._send_media_key(VK_MEDIA_PREV_TRACK)
        logger.debug("Media: Previous track")
    
    def stop(self):
        """Stop playback."""
        self._send_media_key(VK_MEDIA_STOP)
        logger.debug("Media: Stop")
    
    def volume_up(self):
        """Increase volume (media key)."""
        self._send_media_key(VK_VOLUME_UP)
        logger.debug("Media: Volume up")
    
    def volume_down(self):
        """Decrease volume (media key)."""
        self._send_media_key(VK_VOLUME_DOWN)
        logger.debug("Media: Volume down")
    
    def mute(self):
        """Toggle mute (media key)."""
        self._send_media_key(VK_VOLUME_MUTE)
        logger.debug("Media: Mute toggle")
    
    async def play_pause_with_delay(self, delay: float = 0.1):
        """Play/pause with async delay."""
        self.play_pause()
        await asyncio.sleep(delay)


__all__ = ["MediaController"]