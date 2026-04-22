"""
Laptop screen brightness control.
Uses Windows API for brightness adjustment.
"""

import asyncio
from typing import Optional
import screen_brightness_control as sbc

from src.utils.logger import get_logger

logger = get_logger(__name__)


class BrightnessController:
    """
    Screen brightness controller for laptops.
    
    Features:
    - Get/set brightness
    - Fade brightness smoothly
    - Multiple monitor support
    """
    
    def __init__(self):
        self._available = self._check_available()
        
        if self._available:
            try:
                self.monitors = sbc.list_monitors()
                logger.info(f"BrightnessController initialized: {len(self.monitors)} monitor(s)")
            except Exception as e:
                logger.warning(f"Could not list monitors: {e}")
                self.monitors = []
        else:
            logger.warning("Brightness control not available (desktop detected)")
    
    def _check_available(self) -> bool:
        """Check if brightness control is available."""
        try:
            current = sbc.get_brightness()
            return current is not None
        except Exception:
            return False
    
    def is_available(self) -> bool:
        """Check if brightness control is available."""
        return self._available
    
    def get_brightness(self, monitor: Optional[str] = None) -> int:
        """
        Get current brightness level.
        
        Args:
            monitor: Monitor name (None for primary)
            
        Returns:
            Brightness percentage (0-100)
        """
        if not self._available:
            return 100
        
        try:
            if monitor:
                displays = sbc.get_brightness(display=monitor)
                if isinstance(displays, list):
                    return displays[0]
                return displays
            return sbc.get_brightness()[0] if isinstance(sbc.get_brightness(), list) else sbc.get_brightness()
        except Exception as e:
            logger.error(f"Failed to get brightness: {e}")
            return 100
    
    def set_brightness(self, brightness: int, monitor: Optional[str] = None):
        """
        Set screen brightness.
        
        Args:
            brightness: Brightness percentage (0-100)
            monitor: Monitor name (None for all)
        """
        if not self._available:
            logger.debug("Brightness control not available")
            return
        
        try:
            brightness = max(0, min(100, brightness))
            
            if monitor:
                sbc.set_brightness(brightness, display=monitor)
            else:
                sbc.set_brightness(brightness)
            
            logger.debug(f"Brightness set to {brightness}%")
        except Exception as e:
            logger.error(f"Failed to set brightness: {e}")
    
    def brightness_up(self, step: int = 10):
        """
        Increase brightness.
        
        Args:
            step: Percentage to increase
        """
        current = self.get_brightness()
        self.set_brightness(current + step)
    
    def brightness_down(self, step: int = 10):
        """
        Decrease brightness.
        
        Args:
            step: Percentage to decrease
        """
        current = self.get_brightness()
        self.set_brightness(current - step)
    
    async def fade_brightness(self, target: int, duration: float = 1.0, steps: int = 20):
        """
        Smoothly fade brightness to target level.
        
        Args:
            target: Target brightness (0-100)
            duration: Fade duration in seconds
            steps: Number of intermediate steps
        """
        if not self._available:
            return
        
        start = self.get_brightness()
        target = max(0, min(100, target))
        
        if abs(start - target) < 1:
            return
        
        step_size = (target - start) / steps
        step_delay = duration / steps
        
        for i in range(1, steps + 1):
            self.set_brightness(int(start + step_size * i))
            await asyncio.sleep(step_delay)
        
        logger.debug(f"Brightness faded from {start}% to {target}%")


__all__ = ["BrightnessController"]