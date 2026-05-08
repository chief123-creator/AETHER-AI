"""
Windows toast notifications.
Works in background even when app is minimized.
"""

from typing import Optional
from pathlib import Path

try:
    from win10toast import ToastNotifier  # type: ignore[import]
except ImportError:  # pragma: no cover
    ToastNotifier = None  # type: ignore[assignment]

from src.utils.logger import get_logger

logger = get_logger(__name__)


class NotificationManager:
    """
    Windows notification manager.
    
    Uses win10toast for Windows notifications.
    Falls back to tray messages if unavailable.
    """
    
    def __init__(self):
        self._toaster = None
        self._init_toaster()
        logger.info("NotificationManager ready")
    
    def _init_toaster(self):
        """Initialize the toast notifier."""
        if ToastNotifier is not None:
            self._toaster = ToastNotifier()
            logger.debug("Windows toast notifications available")
        else:
            logger.warning("win10toast not installed. Run: pip install win10toast")
            self._toaster = None
    
    def show(
        self,
        title: str,
        message: str,
        duration: int = 5,
        icon_path: Optional[str] = None
    ):
        """
        Show a Windows notification.
        
        Args:
            title: Notification title
            message: Notification body
            duration: Display duration in seconds
            icon_path: Path to custom icon
        """
        try:
            if self._toaster:
                self._toaster.show_toast(
                    title,
                    message,
                    duration=duration,
                    icon_path=icon_path,
                    threaded=True  # Non-blocking
                )
                logger.debug(f"Notification shown: {title}")
            else:
                logger.info(f"Notification (fallback): [{title}] {message}")
                
        except Exception as e:
            logger.error(f"Notification failed: {e}")
    
    def show_reminder(self, message: str):
        """Show a reminder notification."""
        self.show("⏰ Reminder", message, duration=10)
    
    def show_task_complete(self, task_name: str):
        """Show task completion notification."""
        self.show("✅ Task Complete", task_name, duration=5)
    
    def show_error(self, error: str):
        """Show error notification."""
        self.show("❌ Error", error, duration=8)
    
    def show_welcome(self):
        """Show welcome notification."""
        self.show(
            "Aether",
            "Your personal AI assistant is running!\nPress Ctrl+Shift+Space to activate.",
            duration=5
        )


__all__ = ["NotificationManager"]