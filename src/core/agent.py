"""
Main agent orchestrator.
Combines voice, system control, and LLM capabilities.
"""

import asyncio
from typing import Optional, Callable
from enum import Enum

from src.tools.llm.factory import LLMFactory
from src.tools.llm.base import Message, MessageRole
from src.capabilities.voice.voice_manager import VoiceManager, VoiceState
from src.capabilities.system.system_manager import SystemManager, SystemAction
from src.capabilities.system.hotkey_manager import HotkeyManager
from src.core.intent_classifier import IntentClassifier, Intent, IntentType
from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class AgentState(Enum):
    """Agent operational states."""
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    EXECUTING = "executing"
    SPEAKING = "speaking"
    ERROR = "error"


class AetherAgent:
    """
    Main Aether agent orchestrator.
    
    Coordinates all capabilities:
    - Voice interaction
    - System control
    - LLM conversations
    - Intent classification
    """
    
    def __init__(self):
        # Core components
        self.llm = LLMFactory.get_default()
        self.voice = VoiceManager()
        self.system = SystemManager()
        self.hotkeys = HotkeyManager()
        self.classifier = IntentClassifier()
        
        # State
        self.state = AgentState.IDLE
        self.conversation_history: list[Message] = []
        
        # Callbacks
        self.on_state_change: Optional[Callable[[AgentState], None]] = None
        self.on_response: Optional[Callable[[str], None]] = None
        self.on_transcription: Optional[Callable[[str], None]] = None
        self.on_system_action: Optional[Callable[[SystemAction, dict], None]] = None
        
        # Connect voice callbacks
        self.voice.on_state_change = self._on_voice_state_change
        self.voice.on_transcription = self._on_transcription
        self.voice.on_response = self._on_response
        self.voice.on_error = self._on_error
        
        # Register hotkeys
        self._register_hotkeys()
        
        logger.info("AetherAgent initialized")
    
    def _register_hotkeys(self):
        """Register global hotkeys."""
        # Main activation hotkey
        self.hotkeys.register(
            hotkey_id="activate",
            combination=config.config.ui.global_hotkey,
            callback=self._on_hotkey_activate,
            description="Activate voice assistant"
        )
        
        # Voice-only hotkey
        self.hotkeys.register(
            hotkey_id="voice",
            combination=config.config.ui.voice_hotkey,
            callback=self._on_hotkey_voice,
            description="Quick voice command"
        )
        
        logger.info(f"Registered hotkeys: {config.config.ui.global_hotkey}, "
                   f"{config.config.ui.voice_hotkey}")
    
    def _on_hotkey_activate(self):
        """Handle main activation hotkey (called from hotkey thread)."""
        logger.debug("Activation hotkey pressed")
        self._run_async_safe(self.listen_and_respond())
    
    def _on_hotkey_voice(self):
        """Handle voice-only hotkey (called from hotkey thread)."""
        logger.debug("Voice hotkey pressed")
        self._run_async_safe(self.quick_voice_command())
    
    def _run_async_safe(self, coro):
        """
        Safely run a coroutine from a non-async thread.
        
        Args:
            coro: Coroutine to run
        """
        try:
            # Try to get running loop
            try:
                loop = asyncio.get_running_loop()
                # We're in async context, just create task
                asyncio.create_task(coro)
                return
            except RuntimeError:
                # No running loop in this thread
                pass
            
            # Get or create event loop for this thread
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            if loop.is_running():
                # Schedule on running loop
                asyncio.run_coroutine_threadsafe(coro, loop)
                logger.debug("Scheduled coroutine on main loop")
            else:
                # Run in this thread's loop
                loop.run_until_complete(coro)
                
        except Exception as e:
            logger.error(f"Error scheduling async task: {e}")
    
    def _on_voice_state_change(self, voice_state: VoiceState):
        """Map voice state to agent state."""
        state_map = {
            VoiceState.IDLE: AgentState.IDLE,
            VoiceState.LISTENING: AgentState.LISTENING,
            VoiceState.PROCESSING: AgentState.THINKING,
            VoiceState.SPEAKING: AgentState.SPEAKING,
            VoiceState.ERROR: AgentState.ERROR,
        }
        
        self._set_state(state_map.get(voice_state, AgentState.IDLE))
    
    def _on_transcription(self, text: str):
        """Handle transcription result."""
        if self.on_transcription:
            self.on_transcription(text)
    
    def _on_response(self, text: str):
        """Handle LLM response."""
        if self.on_response:
            self.on_response(text)
    
    def _on_error(self, error: str):
        """Handle voice error."""
        logger.error(f"Voice error: {error}")
        self._set_state(AgentState.ERROR)
    
    def _set_state(self, state: AgentState):
        """Update agent state."""
        self.state = state
        logger.debug(f"Agent state: {state.value}")
        
        if self.on_state_change:
            self.on_state_change(state)
    
    async def process_input(self, text: str) -> Optional[str]:
        """
        Process user text input.
        
        Args:
            text: User input text
            
        Returns:
            Response text if applicable
        """
        self._set_state(AgentState.THINKING)
        
        try:
            # Classify intent
            intent = self.classifier.classify(text)
            logger.info(f"Intent: {intent.type.value}, action: {intent.action}")
            
            if intent.type == IntentType.SYSTEM_CONTROL and intent.action:
                # Execute system action
                response = await self._execute_system_action(intent)
                
            elif intent.type == IntentType.VOICE_COMMAND:
                # Handle voice-specific commands
                response = await self._handle_voice_command(text)
                
            else:
                # Chat with LLM
                response = await self._chat(text)
            
            self._set_state(AgentState.IDLE)
            return response
            
        except Exception as e:
            logger.error(f"Error processing input: {e}")
            self._set_state(AgentState.ERROR)
            return f"Sorry, I encountered an error: {str(e)}"
    
    async def _execute_system_action(self, intent: Intent) -> str:
        """
        Execute a system action.
        
        Args:
            intent: Classified intent
            
        Returns:
            Response message
        """
        self._set_state(AgentState.EXECUTING)
        
        action = intent.action
        params = intent.parameters
        
        if self.on_system_action:
            self.on_system_action(action, params)
        
        try:
            await self.system.execute(action, **params)
            
            # Generate response
            responses = {
                SystemAction.VOLUME_UP: "Volume increased",
                SystemAction.VOLUME_DOWN: "Volume decreased",
                SystemAction.VOLUME_MUTE: "Volume muted",
                SystemAction.VOLUME_SET: f"Volume set to {params.get('level', 0.5) * 100:.0f}%",
                SystemAction.MEDIA_PLAY_PAUSE: "Toggled play/pause",
                SystemAction.MEDIA_NEXT: "Next track",
                SystemAction.MEDIA_PREVIOUS: "Previous track",
                SystemAction.MEDIA_STOP: "Playback stopped",
                SystemAction.BRIGHTNESS_UP: "Brightness increased",
                SystemAction.BRIGHTNESS_DOWN: "Brightness decreased",
                SystemAction.BRIGHTNESS_SET: f"Brightness set to {params.get('level', 50)}%",
                SystemAction.LAUNCH_APP: f"Launching {params.get('app_name', 'application')}",
            }
            
            response = responses.get(action, "Done")
            
            # Speak response
            await self.voice.speak(response)
            
            return response
            
        except Exception as e:
            error_msg = f"Failed to {action.value}: {str(e)}"
            logger.error(error_msg)
            await self.voice.speak("Sorry, I couldn't do that")
            return error_msg
    
    async def _handle_voice_command(self, text: str) -> str:
        """
        Handle voice-specific commands.
        
        Args:
            text: Command text
            
        Returns:
            Response message
        """
        text_lower = text.lower()
        
        # Handle stop commands
        if any(word in text_lower for word in ['stop', 'shut up', 'quiet', 'silence']):
            self.voice.stop()
            return "Stopped speaking"
        
        if any(word in text_lower for word in ['speak', 'talk', 'say something']):
            return "I'm here! What would you like to talk about?"
        
        # Try to classify as system command first
        intent = self.classifier.classify(text)
        
        if intent.type == IntentType.SYSTEM_CONTROL and intent.action:
            # Execute system action from voice
            return await self._execute_system_action(intent)
        
        # Default: treat as chat
        return await self._chat(text)
    
    async def _chat(self, message: str) -> str:
        """
        Chat with LLM.
        
        Args:
            message: User message
            
        Returns:
            LLM response
        """
        self.conversation_history.append(
            Message(role=MessageRole.USER, content=message)
        )
        
        response = await self.llm.generate(
            messages=self.conversation_history,
            temperature=config.config.llm.temperature,
            max_tokens=config.config.llm.max_tokens
        )
        
        self.conversation_history.append(
            Message(role=MessageRole.ASSISTANT, content=response.content)
        )
        
        return response.content
    
    async def listen_and_respond(self) -> Optional[str]:
        """
        Listen for voice input and respond.
        
        Returns:
            Response text if successful
        """
        # Use voice manager but with our own processing
        self._set_state(AgentState.LISTENING)
        
        try:
            # Record and transcribe
            audio = await self.voice.recorder.record_until_silence(max_duration=10.0)
            
            if not audio.data:
                logger.warning("No audio recorded")
                self._set_state(AgentState.IDLE)
                return None
            
            self._set_state(AgentState.THINKING)
            transcription = await self.voice.stt.transcribe_with_retry(audio)
            
            if not transcription:
                self._set_state(AgentState.IDLE)
                return None
            
            logger.info(f"Transcribed: '{transcription}'")
            
            if self.on_transcription:
                self.on_transcription(transcription)
            
            # Process through our intent system
            response = await self.process_input(transcription)
            
            # Speak response
            if response:
                self._set_state(AgentState.SPEAKING)
                await self.voice.speak(response)
            
            self._set_state(AgentState.IDLE)
            return response
            
        except Exception as e:
            logger.error(f"Voice pipeline error: {e}")
            self._set_state(AgentState.ERROR)
            await asyncio.sleep(1.0)
            self._set_state(AgentState.IDLE)
            return None
    
    async def quick_voice_command(self):
        """
        Quick voice command without full conversation history.
        """
        return await self.listen_and_respond()
    
    def stop(self):
        """Stop current operation."""
        self.voice.stop()
        self._set_state(AgentState.IDLE)
    
    def clear_history(self):
        """Clear conversation history."""
        self.conversation_history.clear()
        self.voice.clear_history()
        logger.info("Conversation history cleared")
    
    def shutdown(self):
        """Clean shutdown of agent."""
        logger.info("Shutting down AetherAgent")
        self.hotkeys.stop()
        self.voice.close()
        self._set_state(AgentState.IDLE)


__all__ = ["AetherAgent", "AgentState"]