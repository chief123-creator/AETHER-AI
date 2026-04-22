"""
Windows volume control using system APIs.
Production implementation with error handling.
"""

import asyncio
from typing import Optional, Literal
from comtypes import CLSCTX_ALL, POINTER  # ✅ FIXED import
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

from src.utils.logger import get_logger

import comtypes

comtypes.CoInitialize()
logger = get_logger(__name__)


class VolumeController:
    """
    Windows volume controller.
    
    Features:
    - Get/set system volume
    - Mute/unmute
    - Incremental adjustments
    """
    
    def __init__(self):
        self._volume_interface: Optional[IAudioEndpointVolume] = None
        self._initialize()
        
    def _initialize(self):
        try:
            import comtypes
            comtypes.CoInitialize()  # ✅ required on some systems
    
            devices = AudioUtilities.GetSpeakers()
    
            interface = devices.Activate(
                IAudioEndpointVolume._iid_,
                CLSCTX_ALL,
                None
            )
    
            self._volume_interface = interface.QueryInterface(IAudioEndpointVolume)
    
            logger.info("VolumeController initialized")
    
        except Exception as e:
            logger.error(f"Failed to initialize volume control: {e}")
            self._volume_interface = None
    
    def get_volume(self) -> float:
        """
        Get current volume level.
        
        Returns:
            Volume as float between 0.0 and 1.0
        """
        if not self._volume_interface:
            logger.warning("Volume interface not available")
            return 0.0
        
        try:
            return self._volume_interface.GetMasterVolumeLevelScalar()
        except Exception as e:
            logger.error(f"Failed to get volume: {e}")
            return 0.0
    
    def set_volume(self, volume: float):
        """
        Set system volume.
        
        Args:
            volume: Volume level between 0.0 and 1.0
        """
        if not self._volume_interface:
            logger.warning("Volume interface not available")
            return
        
        try:
            volume = max(0.0, min(1.0, volume))
            self._volume_interface.SetMasterVolumeLevelScalar(volume, None)
            logger.debug(f"Volume set to {volume * 100:.0f}%")
        except Exception as e:
            logger.error(f"Failed to set volume: {e}")
    
    def get_mute(self) -> bool:
        """Check if system is muted."""
        if not self._volume_interface:
            return False
        
        try:
            return bool(self._volume_interface.GetMute())
        except Exception as e:
            logger.error(f"Failed to get mute state: {e}")
            return False
    
    def set_mute(self, mute: bool):
        """
        Mute or unmute system audio.
        
        Args:
            mute: True to mute, False to unmute
        """
        if not self._volume_interface:
            logger.warning("Volume interface not available")
            return
        
        try:
            self._volume_interface.SetMute(mute, None)
            logger.debug(f"Mute set to {mute}")
        except Exception as e:
            logger.error(f"Failed to set mute: {e}")
    
    def toggle_mute(self):
        """Toggle mute state."""
        current = self.get_mute()
        self.set_mute(not current)
        return not current
    
    def volume_up(self, step: float = 0.1):
        """
        Increase volume by step.
        
        Args:
            step: Amount to increase (0.0 to 1.0)
        """
        current = self.get_volume()
        self.set_volume(current + step)
    
    def volume_down(self, step: float = 0.1):
        """
        Decrease volume by step.
        
        Args:
            step: Amount to decrease (0.0 to 1.0)
        """
        current = self.get_volume()
        self.set_volume(current - step)
    
    async def fade_volume(self, target: float, duration: float = 1.0, steps: int = 20):
        """
        Smoothly fade volume to target level.
        
        Args:
            target: Target volume (0.0 to 1.0)
            duration: Fade duration in seconds
            steps: Number of intermediate steps
        """
        start = self.get_volume()
        target = max(0.0, min(1.0, target))
        
        if abs(start - target) < 0.01:
            return
        
        step_size = (target - start) / steps
        step_delay = duration / steps
        
        for i in range(1, steps + 1):
            self.set_volume(start + step_size * i)
            await asyncio.sleep(step_delay)
        
        logger.debug(f"Volume faded from {start:.0%} to {target:.0%}")


__all__ = ["VolumeController"]