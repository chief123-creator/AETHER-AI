"""
Keyboard and mouse automation using PyAutoGUI.
"""

import asyncio
import random
import pyautogui
from typing import Tuple, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)

# Safety settings
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


class InputController:
    """
    Keyboard and mouse automation controller.
    
    Features:
    - Type text
    - Press keys/hotkeys
    - Move and click mouse
    - Human-like movement with randomization
    """
    
    def __init__(self):
        self.screen_width, self.screen_height = pyautogui.size()
        logger.info(f"InputController initialized: {self.screen_width}x{self.screen_height}")
    
    # === Keyboard ===
    
    def type_text(self, text: str, interval: float = 0.05):
        """
        Type text with natural timing.
        
        Args:
            text: Text to type
            interval: Delay between keystrokes
        """
        pyautogui.typewrite(text, interval=interval)
        logger.debug(f"Typed: {text[:50]}...")
    
    def press_key(self, key: str):
        """
        Press a single key.
        
        Args:
            key: Key name (e.g., 'enter', 'esc', 'tab')
        """
        pyautogui.press(key)
        logger.debug(f"Pressed: {key}")
    
    def hotkey(self, *keys: str):
        """
        Press a key combination.
        
        Args:
            keys: Keys to press together (e.g., 'ctrl', 'c')
        """
        pyautogui.hotkey(*keys)
        logger.debug(f"Hotkey: {'+'.join(keys)}")
    
    # === Mouse ===
    
    def get_position(self) -> Tuple[int, int]:
        """Get current mouse position."""
        return pyautogui.position()
    
    def move_to(self, x: int, y: int, duration: float = 0.5, human_like: bool = True):
        """
        Move mouse to position.
        
        Args:
            x, y: Target coordinates
            duration: Movement duration
            human_like: Use bezier curve movement
        """
        if human_like:
            pyautogui.moveTo(x, y, duration=duration, tween=pyautogui.easeOutQuad)
        else:
            pyautogui.moveTo(x, y, duration=duration)
        
        logger.debug(f"Mouse moved to ({x}, {y})")
    
    def move_relative(self, dx: int, dy: int, duration: float = 0.3):
        """Move mouse relative to current position."""
        pyautogui.moveRel(dx, dy, duration=duration)
    
    def click(self, x: Optional[int] = None, y: Optional[int] = None, 
              button: str = 'left', clicks: int = 1):
        """
        Click at position.
        
        Args:
            x, y: Click position (None for current)
            button: 'left', 'right', 'middle'
            clicks: Number of clicks
        """
        pyautogui.click(x, y, button=button, clicks=clicks)
        logger.debug(f"Clicked {button} at ({x}, {y})")
    
    def double_click(self, x: Optional[int] = None, y: Optional[int] = None):
        """Double click at position."""
        self.click(x, y, clicks=2)
    
    def right_click(self, x: Optional[int] = None, y: Optional[int] = None):
        """Right click at position."""
        self.click(x, y, button='right')
    
    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None):
        """
        Scroll mouse wheel.
        
        Args:
            clicks: Positive scrolls up, negative scrolls down
            x, y: Position to scroll at
        """
        pyautogui.scroll(clicks, x, y)
        logger.debug(f"Scrolled {clicks} clicks")
    
    def drag_to(self, x: int, y: int, duration: float = 0.5, button: str = 'left'):
        """
        Drag mouse to position.
        
        Args:
            x, y: Target coordinates
            duration: Drag duration
            button: Mouse button to hold
        """
        pyautogui.dragTo(x, y, duration=duration, button=button)
        logger.debug(f"Dragged to ({x}, {y})")
    
    # === Human-like interactions ===
    
    def human_click(self, x: int, y: int):
        """
        Click with human-like behavior (slight randomization).
        """
        # Add small random offset
        offset_x = random.randint(-3, 3)
        offset_y = random.randint(-3, 3)
        
        self.move_to(x + offset_x, y + offset_y, duration=random.uniform(0.3, 0.7))
        asyncio.run_coroutine_threadsafe(
            asyncio.sleep(random.uniform(0.1, 0.3)),
            asyncio.get_event_loop()
        )
        self.click()
    
    def move_mouse_off_screen(self):
        """Move mouse to corner of screen (hides it)."""
        self.move_to(0, 0, duration=0.1)
    
    # === Screenshot ===
    
    def screenshot(self, region: Optional[Tuple[int, int, int, int]] = None):
        """
        Take a screenshot.
        
        Args:
            region: (x, y, width, height) or None for full screen
            
        Returns:
            PIL Image object
        """
        if region:
            return pyautogui.screenshot(region=region)
        return pyautogui.screenshot()
    
    def locate_on_screen(self, image_path: str, confidence: float = 0.9):
        """
        Find image on screen.
        
        Args:
            image_path: Path to image to find
            confidence: Match confidence (0-1)
            
        Returns:
            Box coordinates or None
        """
        try:
            return pyautogui.locateOnScreen(image_path, confidence=confidence)
        except Exception as e:
            logger.debug(f"Image not found: {image_path}")
            return None


__all__ = ["InputController"]