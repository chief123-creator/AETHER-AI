"""
Main application window with full agent integration.
"""

import asyncio
from typing import Optional
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel,
    QSystemTrayIcon, QMenu, QApplication
)
from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QIcon, QAction, QCloseEvent

from src.core.config import config
from src.core.agent import AetherAgent, AgentState
from src.capabilities.system.system_manager import SystemAction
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
        self.message_input.setPlaceholderText("Type a message or command...")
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
        
        self.voice_button = QPushButton("🎤")
        self.voice_button.setFixedSize(40, 40)
        self.voice_button.setToolTip("Voice input (Ctrl+Shift+Space)")
        self.voice_button.setStyleSheet("""
            QPushButton {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 20px;
                font-size: 18px;
            }
            QPushButton:hover {
                background-color: #3d3d3d;
            }
            QPushButton:pressed {
                background-color: #0078d4;
            }
        """)
        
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
        input_layout.addWidget(self.voice_button)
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
                    {message.replace('<', '&lt;').replace('>', '&gt;')}
                </div>
            </div>
        </div>
        """
        self._append_to_display(formatted)
        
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
                    {message.replace('<', '&lt;').replace('>', '&gt;')}
                </div>
            </div>
        </div>
        """
        self._append_to_display(formatted)
        
    def add_system_message(self, message: str):
        """Add a system message to the display."""
        formatted = f"""
        <div style="margin-bottom: 16px; text-align: center;">
            <span style="background-color: #3d3d3d; 
                         color: #a0a0a0; 
                         padding: 4px 12px; 
                         border-radius: 12px;
                         font-size: 11px;">
                {message.replace('<', '&lt;').replace('>', '&gt;')}
            </span>
        </div>
        """
        self._append_to_display(formatted)
        
    def _append_to_display(self, html: str):
        """Append HTML to the chat display."""
        self.chat_display.append(html)
        self.chat_display.verticalScrollBar().setValue(
            self.chat_display.verticalScrollBar().maximum()
        )
        
    def clear(self):
        """Clear the chat display."""
        self.chat_display.clear()
        
    def set_loading(self, loading: bool):
        """Set loading state."""
        self.send_button.setEnabled(not loading)
        self.message_input.setEnabled(not loading)
        self.voice_button.setEnabled(not loading)


class MainWindow(QMainWindow):
    """
    Main application window with AetherAgent integration.
    """
    
    def __init__(self):
        super().__init__()
        
        # Initialize agent
        self.agent = AetherAgent()
        
        # Connect agent callbacks
        self.agent.on_state_change = self._on_agent_state_change
        self.agent.on_response = self._on_agent_response
        self.agent.on_transcription = self._on_transcription
        self.agent.on_system_action = self._on_system_action
        
        self._setup_ui()
        self._setup_tray()
        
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
        self.chat_widget.voice_button.clicked.connect(self._handle_voice_input_slot)
        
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
            "Hello! I'm Aether, your personal AI assistant.\n\n"
            "I can help you with:\n"
            "• Voice commands (try \"volume up\" or \"open chrome\")\n"
            "• System control (volume, brightness, media)\n"
            "• Answering questions\n"
            "• Browser automation\n\n"
            "🧠 I'll remember our conversations and learn about you!\n"
            "    Try telling me: \"My name is [your name]\" or \"I like [your interest]\"\n\n"
            "Press Ctrl+Shift+Space anywhere to activate voice input!"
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
        
        title = QLabel("Aether")
        title.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        
        self.status_indicator = QLabel("●")
        self.status_indicator.setToolTip("Agent status")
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
        
        icon_path = Path(__file__).parent.parent / "resources" / "icons" / "tray_icon.png"
        if icon_path.exists():
            self.tray_icon.setIcon(QIcon(str(icon_path)))
        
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
        
    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.activateWindow()
    
    def _on_agent_state_change(self, state: AgentState):
        """Handle agent state changes."""
        state_messages = {
            AgentState.IDLE: "Ready",
            AgentState.LISTENING: "🎤 Listening...",
            AgentState.THINKING: "💭 Thinking...",
            AgentState.EXECUTING: "⚡ Executing...",
            AgentState.SPEAKING: "🔊 Speaking...",
            AgentState.ERROR: "❌ Error"
        }
        
        self.status_label.setText(state_messages.get(state, "Ready"))
        
        colors = {
            AgentState.IDLE: "#00ff00",
            AgentState.LISTENING: "#ffaa00",
            AgentState.THINKING: "#00aaff",
            AgentState.EXECUTING: "#ff6600",
            AgentState.SPEAKING: "#aa00ff",
            AgentState.ERROR: "#ff0000"
        }
        
        color = colors.get(state, "#00ff00")
        self.status_indicator.setStyleSheet(f"QLabel {{ color: {color}; font-size: 12px; }}")
        
        # Update voice button
        if state == AgentState.LISTENING:
            self.chat_widget.voice_button.setText("⏺️")
            self.chat_widget.voice_button.setStyleSheet("""
                QPushButton {
                    background-color: #ff0000;
                    color: #ffffff;
                    border: 1px solid #ff4444;
                    border-radius: 20px;
                    font-size: 18px;
                }
            """)
        else:
            self.chat_widget.voice_button.setText("🎤")
            self.chat_widget.voice_button.setStyleSheet("""
                QPushButton {
                    background-color: #2d2d2d;
                    color: #ffffff;
                    border: 1px solid #3d3d3d;
                    border-radius: 20px;
                    font-size: 18px;
                }
                QPushButton:hover {
                    background-color: #3d3d3d;
                }
            """)
    
    def _on_agent_response(self, text: str):
        """Handle agent response."""
        self.chat_widget.add_assistant_message(text)
    
    def _on_transcription(self, text: str):
        """Handle transcription result."""
        self.chat_widget.add_system_message(f'🎤 "{text}"')
    
    def _on_system_action(self, action: SystemAction, params: dict):
        """Handle system action execution."""
        self.chat_widget.add_system_message(f"⚡ {action.value}: {params}")
    
    @Slot(str)
    def _handle_user_message_slot(self, message: str):
        """Wrapper slot for user message handling."""
        asyncio.ensure_future(self._handle_user_message(message))
    
    async def _handle_user_message(self, message: str):
        """Handle user text message."""
        self.chat_widget.add_user_message(message)
        self.chat_widget.set_loading(True)
        
        try:
            # Check for memory-related commands
            response = None
            message_lower = message.lower()
            
            if any(phrase in message_lower for phrase in ['what do you remember', 'memory stats', 'how much do you remember']):
                stats = await self.agent.get_memory_stats()
                response = f"🧠 Memory Stats:\n"
                response += f"• Current conversation: {stats['short_term_messages']} messages\n"
                response += f"• Long-term vectors: {stats['long_term_vectors']['total']}\n"
                response += f"• User facts learned: {stats['user_facts']}\n"
                response += f"• Daily tasks: {stats['daily_summary']['tasks_completed']} completed"
                
            elif message_lower.startswith('do you remember') or message_lower.startswith('recall'):
                query = message_lower.replace('do you remember', '').replace('recall', '').strip()
                results = await self.agent.search_memory(query)
                if results:
                    response = f"🔍 I found {len(results)} relevant memories:\n"
                    for r in results[:3]:
                        response += f"• {r.get('document', '')[:100]}...\n"
                else:
                    response = "I don't remember anything about that."
            
            elif any(phrase in message_lower for phrase in ['what do you know about me', 'my profile', 'who am i']):
                profile = await self.agent.get_user_profile()
                response = f"👤 Here's what I know about you:\n{profile}"
            
            if response:
                self.chat_widget.add_assistant_message(response)
            else:
                response = await self.agent.process_input(message)
                if response:
                    self.chat_widget.add_assistant_message(response)
                
        except Exception as e:
            logger.error(f"Error: {e}")
            self.chat_widget.add_system_message(f"Error: {str(e)}")
            
        finally:
            self.chat_widget.set_loading(False)
    
    @Slot()
    def _handle_voice_input_slot(self):
        """Wrapper slot for voice input handling."""
        asyncio.ensure_future(self._handle_voice_input())
    
    async def _handle_voice_input(self):
        """Handle voice input button click."""
        if self.agent.state != AgentState.IDLE:
            self.agent.stop()
            return
        
        self.chat_widget.set_loading(True)
        
        try:
            await self.agent.listen_and_respond()
        except Exception as e:
            logger.error(f"Voice error: {e}")
            self.chat_widget.add_system_message(f"Voice error: {str(e)}")
        finally:
            self.chat_widget.set_loading(False)
            
    def closeEvent(self, event: QCloseEvent):
        """Handle window close event."""
        event.ignore()
        self.hide()
        self.tray_icon.showMessage(
            "Aether",
            "Application minimized to system tray\nCtrl+Shift+Space to activate",
            QSystemTrayIcon.MessageIcon.Information,
            2000
        )
        
    def _quit_app(self):
        """Quit the application."""
        logger.info("Quitting application...")
        self.agent.shutdown()
        self.tray_icon.hide()
        QApplication.quit()