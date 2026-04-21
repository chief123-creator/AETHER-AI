"""
Aether - Personal AI Desktop Assistant
Production entry point.
"""

import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
import qasync

from src.ui.windows.main_window import MainWindow
from src.core.config import config
from src.utils.logger import get_logger, logger as root_logger
from src import __version__

logger = get_logger(__name__)


def setup_application() -> QApplication:
    """
    Setup and configure the QApplication.
    
    Returns:
        Configured QApplication instance
    """
    # Enable High DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    # Create application
    app = QApplication(sys.argv)
    app.setApplicationName("Aether")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Aether")
    
    # Set application icon
    icon_path = Path(__file__).parent / "ui" / "resources" / "icons" / "app_icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    
    return app


async def cleanup():
    """
    Cleanup resources before exit.
    """
    logger.info("Cleaning up resources...")
    # Add cleanup tasks here (close browser, save state, etc.)
    await asyncio.sleep(0.1)
    logger.info("Cleanup complete")


def main():
    """
    Main entry point.
    """
    try:
        logger.info(f"Starting Aether v{__version__}")
        logger.info(f"Configuration: debug={config.config.debug}, "
                   f"llm_provider={config.config.llm.provider}")
        
        # Setup Qt application
        app = setup_application()
        
        # Setup async event loop
        loop = qasync.QEventLoop(app)
        asyncio.set_event_loop(loop)
        
        # Create and show main window
        window = MainWindow()
        
        if not config.config.ui.start_minimized:
            window.show()
        else:
            logger.info("Starting minimized to system tray")
            window.hide()
        
        # Schedule cleanup on exit
        app.aboutToQuit.connect(lambda: asyncio.ensure_future(cleanup()))
        
        logger.info("Application initialized successfully")
        
        # Run application
        with loop:
            exit_code = loop.run_forever()
            
        logger.info(f"Application exiting with code {exit_code}")
        sys.exit(exit_code)
        
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()