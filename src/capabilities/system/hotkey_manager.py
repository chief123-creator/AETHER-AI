"""
Global hotkey registration for Windows.
Uses multiple methods with fallback for reliability.
"""

import asyncio
import threading
from typing import Optional, Callable, Dict, List
from dataclasses import dataclass

from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class HotkeyBinding:
    """Represents a registered hotkey."""
    id: str
    combination: str
    callback: Callable
    description: str
    enabled: bool = True


class HotkeyManager:
    """
    Global hotkey manager with multiple backend support.
    
    Features:
    - Try keyboard library first (requires admin)
    - Fallback to pynput (works without admin)
    - Fallback to Qt shortcuts (within app only)
    """
    
    def __init__(self):
        self._bindings: Dict[str, HotkeyBinding] = {}
        self._active_hooks: Dict[str, any] = {}
        self._running = False
        self._lock = threading.Lock()
        self._backend = None
        
        # Try to initialize the best available backend
        self._initialize_backend()
        
        logger.info(f"HotkeyManager initialized with backend: {self._backend}")
    
    def _initialize_backend(self):
        """Initialize the best available hotkey backend."""
        # Try pynput first (works without admin on Windows)
        try:
            from pynput import keyboard as pynput_keyboard
            self.pynput_listener = None
            self.pynput_combinations = {}
            self._backend = "pynput"
            logger.info("Using pynput backend (no admin required)")
            return
        except ImportError:
            logger.debug("pynput not available")
        
        # Try keyboard library (requires admin but more reliable)
        try:
            import keyboard
            self._backend = "keyboard"
            logger.info("Using keyboard backend (may require admin)")
            return
        except ImportError:
            logger.debug("keyboard not available")
        
        # Fallback to Qt-only (only works when app is focused)
        self._backend = "qt"
        logger.warning("No global hotkey backend available. Hotkeys only work when app is focused.")
    
    def register(
        self,
        hotkey_id: str,
        combination: str,
        callback: Callable,
        description: str = "",
        enabled: bool = True
    ) -> bool:
        """
        Register a new hotkey.
        
        Args:
            hotkey_id: Unique identifier
            combination: Key combination (e.g., 'ctrl+shift+space')
            callback: Function to call
            description: Human-readable description
            enabled: Whether initially enabled
            
        Returns:
            True if registered
        """
        with self._lock:
            if hotkey_id in self._bindings:
                logger.warning(f"Hotkey '{hotkey_id}' already registered")
                return False
            
            binding = HotkeyBinding(
                id=hotkey_id,
                combination=combination.lower(),
                callback=callback,
                description=description,
                enabled=enabled
            )
            
            self._bindings[hotkey_id] = binding
            
            if enabled:
                self._enable_hotkey(binding)
            
            logger.info(f"Registered hotkey '{hotkey_id}': {combination}")
            return True
    
    def _enable_hotkey(self, binding: HotkeyBinding):
        """Enable a single hotkey binding."""
        try:
            if self._backend == "pynput":
                self._enable_pynput(binding)
            elif self._backend == "keyboard":
                self._enable_keyboard(binding)
            else:
                logger.warning(f"Hotkey '{binding.id}' will only work when app is focused")
                
        except Exception as e:
            logger.error(f"Failed to register hotkey '{binding.combination}': {e}")
    
    def _enable_pynput(self, binding: HotkeyBinding):
        """Enable hotkey using pynput."""
        from pynput import keyboard as pynput_keyboard
        
        # Parse combination
        keys = self._parse_combination(binding.combination)
        
        if not keys:
            logger.error(f"Invalid combination: {binding.combination}")
            return
        
        # Store the combination
        self.pynput_combinations[binding.id] = {
            'keys': keys,
            'callback': binding.callback,
            'pressed': set()
        }
        
        # Start listener if not already running
        if self.pynput_listener is None:
            self.pynput_listener = pynput_keyboard.Listener(
                on_press=self._on_pynput_press,
                on_release=self._on_pynput_release
            )
            self.pynput_listener.start()
            logger.info("Pynput listener started")
    
    def _on_pynput_press(self, key):
        """Handle pynput key press."""
        try:
            key_str = self._pynput_key_to_string(key)
            
            for binding_id, info in self.pynput_combinations.items():
                if key_str in info['keys']:
                    info['pressed'].add(key_str)
                    
                    # Check if all required keys are pressed
                    if set(info['keys']) == info['pressed']:
                        binding = self._bindings.get(binding_id)
                        if binding and binding.enabled:
                            logger.debug(f"Hotkey triggered: {binding.combination}")
                            threading.Thread(target=binding.callback, daemon=True).start()
                            
        except Exception as e:
            logger.error(f"Pynput press error: {e}")
    
    def _on_pynput_release(self, key):
        """Handle pynput key release."""
        try:
            key_str = self._pynput_key_to_string(key)
            
            for info in self.pynput_combinations.values():
                if key_str in info['pressed']:
                    info['pressed'].discard(key_str)
                    
        except Exception as e:
            logger.error(f"Pynput release error: {e}")
    
    def _pynput_key_to_string(self, key) -> str:
        """Convert pynput key to string."""
        from pynput.keyboard import Key
        
        if key == Key.ctrl_l or key == Key.ctrl_r:
            return 'ctrl'
        elif key == Key.alt_l or key == Key.alt_r:
            return 'alt'
        elif key == Key.shift_l or key == Key.shift_r:
            return 'shift'
        elif key == Key.cmd_l or key == Key.cmd_r:
            return 'cmd'
        elif key == Key.space:
            return 'space'
        elif hasattr(key, 'char') and key.char:
            return key.char.lower()
        else:
            return str(key).replace('Key.', '').lower()
    
    def _enable_keyboard(self, binding: HotkeyBinding):
        """Enable hotkey using keyboard library."""
        import keyboard
        
        def wrapper():
            if binding.enabled:
                logger.debug(f"Hotkey triggered: {binding.combination}")
                threading.Thread(target=binding.callback, daemon=True).start()
        
        keyboard.add_hotkey(binding.combination, wrapper)
        self._active_hooks[binding.id] = wrapper
        logger.debug(f"Hotkey '{binding.id}' activated via keyboard library")
    
    def _parse_combination(self, combination: str) -> List[str]:
        """Parse key combination string."""
        parts = combination.lower().split('+')
        return [p.strip() for p in parts if p.strip()]
    
    def unregister(self, hotkey_id: str) -> bool:
        """Unregister a hotkey."""
        with self._lock:
            if hotkey_id not in self._bindings:
                return False
            
            binding = self._bindings[hotkey_id]
            
            if self._backend == "pynput" and hotkey_id in self.pynput_combinations:
                del self.pynput_combinations[hotkey_id]
            elif self._backend == "keyboard" and hotkey_id in self._active_hooks:
                try:
                    import keyboard
                    keyboard.remove_hotkey(self._active_hooks[hotkey_id])
                except:
                    pass
                del self._active_hooks[hotkey_id]
            
            del self._bindings[hotkey_id]
            logger.info(f"Unregistered hotkey '{hotkey_id}'")
            return True
    
    def enable(self, hotkey_id: str) -> bool:
        """Enable a hotkey."""
        with self._lock:
            if hotkey_id not in self._bindings:
                return False
            
            binding = self._bindings[hotkey_id]
            binding.enabled = True
            logger.info(f"Enabled hotkey '{hotkey_id}'")
            return True
    
    def disable(self, hotkey_id: str) -> bool:
        """Disable a hotkey."""
        with self._lock:
            if hotkey_id not in self._bindings:
                return False
            
            binding = self._bindings[hotkey_id]
            binding.enabled = False
            logger.info(f"Disabled hotkey '{hotkey_id}'")
            return True
    
    def get_bindings(self) -> List[Dict]:
        """Get all registered bindings."""
        return [
            {
                'id': b.id,
                'combination': b.combination,
                'description': b.description,
                'enabled': b.enabled,
                'backend': self._backend
            }
            for b in self._bindings.values()
        ]
    
    def stop(self):
        """Stop the hotkey manager."""
        if self._backend == "pynput" and self.pynput_listener:
            self.pynput_listener.stop()
            self.pynput_listener = None
        
        self._bindings.clear()
        self.pynput_combinations.clear()
        self._active_hooks.clear()
        logger.info("HotkeyManager stopped")


__all__ = ["HotkeyManager", "HotkeyBinding"]