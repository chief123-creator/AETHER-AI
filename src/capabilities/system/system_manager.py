"""
Unified system control manager.
Orchestrates all system control capabilities.
"""

import asyncio
from typing import Optional
from enum import Enum

from src.capabilities.system.volume_control import VolumeController
from src.capabilities.system.app_launcher import AppLauncher
from src.capabilities.system.media_control import MediaController
from src.capabilities.system.brightness_control import BrightnessController
from src.capabilities.system.keyboard_mouse import InputController
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SystemAction(Enum):
    """System control actions."""
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    VOLUME_SET = "volume_set"
    VOLUME_MUTE = "volume_mute"
    
    BRIGHTNESS_UP = "brightness_up"
    BRIGHTNESS_DOWN = "brightness_down"
    BRIGHTNESS_SET = "brightness_set"
    
    MEDIA_PLAY_PAUSE = "media_play_pause"
    MEDIA_NEXT = "media_next"
    MEDIA_PREVIOUS = "media_previous"
    MEDIA_STOP = "media_stop"
    
    LAUNCH_APP = "launch_app"
    CLOSE_APP = "close_app"
    
    TYPE_TEXT = "type_text"
    PRESS_KEY = "press_key"
    HOTKEY = "hotkey"
    CLICK = "click"


class SystemManager:
    """
    Unified system control manager.
    
    Provides a single interface for all system control operations.
    """
    
    def __init__(self):
        self.volume = VolumeController()
        self.apps = AppLauncher()
        self.media = MediaController()
        self.brightness = BrightnessController()
        self.input = InputController()
        
        logger.info("SystemManager initialized")
    
    async def execute(self, action: SystemAction, **kwargs):
        """
        Execute a system action.
        
        Args:
            action: Action to execute
            **kwargs: Action-specific parameters
        """
        logger.info(f"Executing system action: {action.value}")
        
        try:
            if action == SystemAction.VOLUME_UP:
                step = kwargs.get('step', 0.1)
                self.volume.volume_up(step)
                
            elif action == SystemAction.VOLUME_DOWN:
                step = kwargs.get('step', 0.1)
                self.volume.volume_down(step)
                
            elif action == SystemAction.VOLUME_SET:
                level = kwargs.get('level', 0.5)
                fade = kwargs.get('fade', False)
                if fade:
                    await self.volume.fade_volume(level)
                else:
                    self.volume.set_volume(level)
                    
            elif action == SystemAction.VOLUME_MUTE:
                mute = kwargs.get('mute')
                if mute is None:
                    self.volume.toggle_mute()
                else:
                    self.volume.set_mute(mute)
                    
            elif action == SystemAction.BRIGHTNESS_UP:
                step = kwargs.get('step', 10)
                self.brightness.brightness_up(step)
                
            elif action == SystemAction.BRIGHTNESS_DOWN:
                step = kwargs.get('step', 10)
                self.brightness.brightness_down(step)
                
            elif action == SystemAction.BRIGHTNESS_SET:
                level = kwargs.get('level', 50)
                fade = kwargs.get('fade', False)
                if fade:
                    await self.brightness.fade_brightness(level)
                else:
                    self.brightness.set_brightness(level)
                    
            elif action == SystemAction.MEDIA_PLAY_PAUSE:
                self.media.play_pause()
                
            elif action == SystemAction.MEDIA_NEXT:
                self.media.next_track()
                
            elif action == SystemAction.MEDIA_PREVIOUS:
                self.media.previous_track()
                
            elif action == SystemAction.MEDIA_STOP:
                self.media.stop()
                
            elif action == SystemAction.LAUNCH_APP:
                app_name = kwargs.get('app_name')
                if app_name:
                    success = self.apps.launch(app_name)
                    if not success:
                        logger.warning(f"Failed to launch: {app_name}")
                        
            elif action == SystemAction.TYPE_TEXT:
                text = kwargs.get('text', '')
                interval = kwargs.get('interval', 0.05)
                self.input.type_text(text, interval)
                
            elif action == SystemAction.PRESS_KEY:
                key = kwargs.get('key')
                if key:
                    self.input.press_key(key)
                    
            elif action == SystemAction.HOTKEY:
                keys = kwargs.get('keys', [])
                if keys:
                    self.input.hotkey(*keys)
                    
            elif action == SystemAction.CLICK:
                x = kwargs.get('x')
                y = kwargs.get('y')
                button = kwargs.get('button', 'left')
                if x is not None and y is not None:
                    self.input.click(x, y, button)
                else:
                    self.input.click(button=button)
                    
        except Exception as e:
            logger.error(f"Failed to execute {action.value}: {e}")
            raise
    
    def get_status(self) -> dict:
        """
        Get current system status.
        
        Returns:
            Dictionary with volume, brightness, etc.
        """
        return {
            'volume': self.volume.get_volume(),
            'muted': self.volume.get_mute(),
            'brightness': self.brightness.get_brightness() if self.brightness.is_available() else None,
            'mouse_position': self.input.get_position()
        }


__all__ = ["SystemManager", "SystemAction"]