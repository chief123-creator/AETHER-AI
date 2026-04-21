"""
Main application window.
"""

import asyncio
from typing import Optional
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel, QSplitter,
    QSystemTrayIcon, QMenu
)
from PySide6.QtCore import Qt, QSize, Signal, Slot, QTimer
from PySide6.QtGui import QIcon, QAction, QCloseEvent, QFont

import qasync

from src.core.config import config
from src.tools.llm.factory import LLMFactory
from src.tools.llm.base import Message, MessageRole
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ChatWidget(QWidget):
    """
    Chat interface widget.
    """
    
    message_sent = Signal(str)
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._setup_ui()
        self.conversation: list[Message] = []
        
    def _setup_ui(self):
        """Setup the chat UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        
        # Chat history display
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 12px;
                font-size: 13px;
            }
        """)
        
        # Input area
        input_layout = QHBoxLayout()
        input_layout.setSpacing(10)
        
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("Type your message... (Ctrl+Enter to send)")
        self.message_input.setStyleSheet("""
            QLineEdit {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 20px;
                padding: 10px 15px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #0078d4;
            }
        """)
        self.message_input.returnPressed.connect(self._send_message)
        
        self.send_button = QPushButton("Send")
        self.send_button.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 20px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1084e0;
            }
            QPushButton:pressed {
                background-color: #0060b0;
            }
            QPushButton:disabled {
                background-color: #3d3d3d;
                color: #808080;
            }
        """)
        self.send_button.clicked.connect(self._send_message)
        
        input_layout.addWidget(self.message_input)
        input_layout.addWidget(self.send_button)
        
        layout.addWidget(self.chat_display, 1)
        layout.addLayout(input_layout)
        
    def _send_message(self):
        """Send the current message."""
        message = self.message_input.text().strip()
        if not message:
            return
            
        self.message_sent.emit(message)
        self.message_input.clear()
        
    def add_user_message(self, message: str):
        """Add a user message to the display."""
        formatted = f"""
        <div style="margin-bottom: 16px;">
            <div style="display: flex; justify-content: flex-end;">
                <div style="background-color: #0078d4; 
                            color: white; 
                            padding: 10px 16px; 
                            border-radius: 18px 18px 4px 18px;
                            max-width: 70%;
                            font-size: 13px;">
                    {message}
                </div>
            </div>
        </div>
        """
        self._append_to_display(formatted)
        self.conversation.append(Message(role=MessageRole.USER, content=message))
        
    def add_assistant_message(self, message: str):
        """Add an assistant message to the display."""
        formatted = f"""
        <div style="margin-bottom: 16px;">
            <div style="display: flex; justify-content: flex-start;">
                <div style="background-color: #2d2d2d; 
                            color: #ffffff; 
                            padding: 10px 16px; 
                            border-radius: 18px 18px 18px 4px;
                            max-width: 70%;
                            font-size: 13px;">
                    {message}
                </div>
            </div>
        </div>
        """
        self._append_to_display(formatted)
        self.conversation.append(Message(role=MessageRole.ASSISTANT, content=message))
        
    def add_system_message(self, message: str):
        """Add a system message to the display."""
        formatted = f"""
        <div style="margin-bottom: 16px; text-align: center;">
            <span style="background-color: #3d3d3d; 
                         color: #a0a0a0; 
                         padding: 4px 12px; 
                         border-radius: 12px;
                         font-size: 11px;">
                {message}
            </span>
        </div>
        """
        self._append_to_display(formatted)
        
    def _append_to_display(self, html: str):
        """Append HTML to the chat display."""
        self.chat_display.append(html)
        # Scroll to bottom
        self.chat_display.verticalScrollBar().setValue(
            self.chat_display.verticalScrollBar().maximum()
        )
        
    def clear(self):
        """Clear the chat display."""
        self.chat_display.clear()
        self.conversation.clear()
        
    def set_loading(self, loading: bool):
        """Set loading state."""
        self.send_button.setEnabled(not loading)
        self.message_input.setEnabled(not loading)


class MainWindow(QMainWindow):
    """
    Main application window.
    """
    
    def __init__(self):
        super().__init__()
        
        self.llm = LLMFactory.get_default()
        self._setup_ui()
        self._setup_tray()
        self._setup_shortcuts()
        
        logger.info("MainWindow initialized")
        
    def _setup_ui(self):
        """Setup the main window UI."""
        self.setWindowTitle("Aether - Personal AI Assistant")
        self.resize(config.config.ui.window_width, 
                   config.config.ui.window_height)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header
        header = self._create_header()
        layout.addWidget(header)
        
        # Chat widget
        self.chat_widget = ChatWidget()
        self.chat_widget.message_sent.connect(self._handle_user_message_slot)
        layout.addWidget(self.chat_widget, 1)
        
        # Status bar
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("""
            QLabel {
                padding: 5px 15px;
                background-color: #1e1e1e;
                color: #808080;
                font-size: 11px;
                border-top: 1px solid #2d2d2d;
            }
        """)
        layout.addWidget(self.status_label)
        
        # Apply window style
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
        """)
        
        # Welcome message
        self.chat_widget.add_assistant_message(
            "Hello! I'm Aether, your personal AI assistant. "
            "I can help you with tasks, answer questions, control your PC, "
            "and automate browser actions. How can I help you today?"
        )
        
    def _create_header(self) -> QWidget:
        """Create the header widget."""
        header = QWidget()
        header.setFixedHeight(50)
        header.setStyleSheet("""
            QWidget {
                background-color: #252525;
                border-bottom: 1px solid #3d3d3d;
            }
        """)
        
        layout = QHBoxLayout(header)
        layout.setContentsMargins(15, 0, 15, 0)
        
        # Title
        title = QLabel("Aether")
        title.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        
        # Status indicator
        self.status_indicator = QLabel("●")
        self.status_indicator.setStyleSheet("""
            QLabel {
                color: #00ff00;
                font-size: 12px;
            }
        """)
        
        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(self.status_indicator)
        
        return header
        
    def _setup_tray(self):
        """Setup system tray icon."""
        self.tray_icon = QSystemTrayIcon(self)
        
        # Set icon
        icon_path = Path(__file__).parent.parent / "resources" / "icons" / "tray_icon.png"
        if icon_path.exists():
            self.tray_icon.setIcon(QIcon(str(icon_path)))
        
        # Tray menu
        tray_menu = QMenu()
        
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        hide_action = QAction("Hide", self)
        hide_action.triggered.connect(self.hide)
        tray_menu.addAction(hide_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()
        
    def _setup_shortcuts(self):
        """Setup keyboard shortcuts."""
        # Global hotkey is handled separately via keyboard library
        
    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.activateWindow()
                
    @Slot(str)
    def _handle_user_message_slot(self, message: str):
        """Handle user message signal."""
        asyncio.ensure_future(self._handle_user_message(message))
    
    async def _handle_user_message(self, message: str):
        
        """Handle user message."""
        logger.info(f"User message: {message[:50]}...")
        # Display user message
        self.chat_widget.add_user_message(message)
        
        # Set loading state
        self.chat_widget.set_loading(True)
        self.status_label.setText("Thinking...")
        self.status_indicator.setStyleSheet("QLabel { color: #ffaa00; font-size: 12px; }")
        
        try:
            # Get AI response
            response = await self.llm.generate(
                messages=self.chat_widget.conversation,
                temperature=config.config.llm.temperature,
                max_tokens=config.config.llm.max_tokens
            )
            
            # Display response
            self.chat_widget.add_assistant_message(response.content)
            
            # Log usage
            logger.debug(f"LLM usage: {response.usage}")
            
        except Exception as e:
            logger.error(f"Error getting response: {e}")
            self.chat_widget.add_system_message(f"Error: {str(e)}")
            
        finally:
            # Reset loading state
            self.chat_widget.set_loading(False)
            self.status_label.setText("Ready")
            self.status_indicator.setStyleSheet("QLabel { color: #00ff00; font-size: 12px; }")
            
    def closeEvent(self, event: QCloseEvent):
        """Handle window close event."""
        event.ignore()
        self.hide()
        self.tray_icon.showMessage(
            "Aether",
            "Application minimized to system tray",
            QSystemTrayIcon.MessageIcon.Information,
            2000
        )
        
    def _quit_app(self):
        """Quit the application."""
        logger.info("Quitting application...")
        self.tray_icon.hide()
        QApplication.quit()