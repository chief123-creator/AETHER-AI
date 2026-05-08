"""
Main agent orchestrator.
Combines voice, system control, and LLM capabilities.
"""

import asyncio
from email.mime import message
from typing import Any, Dict, List, Optional, Callable
from enum import Enum

from src.core.task_queue import TaskQueue, TaskPriority
from src.core.scheduler import Scheduler
from src.tools.notifications import NotificationManager
from src.tools.llm.factory import LLMFactory
from src.tools.llm.base import Message, MessageRole
from src.capabilities.voice.voice_manager import VoiceManager, VoiceState
from src.capabilities.system.system_manager import SystemManager, SystemAction
from src.capabilities.system.hotkey_manager import HotkeyManager
from src.core.intent_classifier import IntentClassifier, Intent, IntentType
from src.core.config import config
from src.utils.logger import get_logger
from src.capabilities.browser.test_taker import TestTaker
from src.capabilities.browser.web_researcher import WebResearcher
from src.core.memory.memory_manager import MemoryManager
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

        #self browser tasks
        self.test_taker: Optional[TestTaker] = None
        self.researcher: Optional[WebResearcher] = None
        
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

        #Memory manager
        self.memory = MemoryManager()
        
        # Register hotkeys
        self._register_hotkeys()

        # Task queue and scheduler
        self.task_queue = TaskQueue(max_concurrent=3)
        self.scheduler = Scheduler()
        self.notifications = NotificationManager()

        # Start scheduler in background
        self.scheduler.start()

        # Set up scheduler callback
        self.scheduler.on_reminder = self._on_reminder

        logger.info("AetherAgent initialized with scheduler and notifications")
        
        logger.info("AetherAgent initialized with memory")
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

        # Add reminder method:
    async def set_reminder(self, message: str, delay_seconds: float) -> str:
        """Set a reminder."""
        task_id = self.scheduler.schedule_reminder(
            message=message,
            delay_seconds=delay_seconds,
            callback=self._reminder_callback
        )
        return task_id

    async def _reminder_callback(self, message: str):
        """Reminder callback - shows notification and speaks."""
        self.notifications.show_reminder(message)
        await self.voice.speak(f"Reminder: {message}")

    def _on_reminder(self, task):
        """Handle reminder firing."""
        self.notifications.show_reminder(task.name)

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
        """Process user text input with memory tracking."""
        self._set_state(AgentState.THINKING)

        # Start tracking this task
        task_id = self.memory.start_task("user_input", text[:100])

        try:
            intent = self.classifier.classify(text)
            logger.info(f"Intent: {intent.type.value}, action: {intent.action}")

            if intent.type == IntentType.SYSTEM_CONTROL and intent.action:
                response = await self._execute_system_action(intent)
                self.memory.complete_task(task_id, response)

            elif intent.type == IntentType.VOICE_COMMAND:
                response = await self._handle_voice_command(text)
                self.memory.complete_task(task_id, response)

            else:
                response = await self._chat(text)
                self.memory.complete_task(task_id, "chat_response")

            self._set_state(AgentState.IDLE)
            return response

        except Exception as e:
            logger.error(f"Error processing input: {e}")
            self._set_state(AgentState.ERROR)
            self.memory.complete_task(task_id, f"error: {str(e)}")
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
            
            # Record app launch in memory
            if action == SystemAction.LAUNCH_APP:
                app_name = params.get('app_name', '')
                if app_name:
                    self.memory.episodic.record_app_launch(app_name)
                    logger.info(f"Recorded app launch: {app_name}")
            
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
        Chat with LLM - now with memory context.
        """
        # Store user message in short-term memory
        self.memory.remember_message(MessageRole.USER, message)

        # Extract facts about the user
        self.memory.extract_facts_from_message(message)

        # Get user context for personalized responses
        user_context = self.memory.get_user_context()

        # Build messages with context
        messages = []

        # Add system message with user context if available
        if user_context:
            system_prompt = f"""You are Aether, a helpful AI assistant. 
    You know the following about the user:
    {user_context}

    Use this information to personalize your responses when relevant."""
            messages.append(Message(role=MessageRole.SYSTEM, content=system_prompt))

        # Add recent conversation history
        recent_messages = self.memory.get_conversation_context(max_messages=10)
        messages.extend(recent_messages)

        # Get AI response
        response = await self.llm.generate(
            messages=messages,
            temperature=config.config.llm.temperature,
            max_tokens=config.config.llm.max_tokens
        )

        # Store assistant response
        self.memory.remember_message(MessageRole.ASSISTANT, response.content)

        # Also update conversation history (for backward compatibility)
        self.conversation_history.append(Message(role=MessageRole.USER, content=message))
        self.conversation_history.append(Message(role=MessageRole.ASSISTANT, content=response.content))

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
        self.memory.clear_conversation()  
        self.conversation_history.clear()
        self.voice.clear_history()
        logger.info("Conversation history cleared")
    
    def shutdown(self):
        """Clean shutdown of agent."""
        logger.info("Shutting down AetherAgent")
        logger.info("Shutting down AetherAgent")
        self.hotkeys.stop()
        self.voice.close()
        self._set_state(AgentState.IDLE)

    #memory management methods (wrappers around MemoryManager)
    async def get_memory_stats(self) -> Dict:
        """Get memory statistics."""
        return self.memory.get_stats()

    async def search_memory(self, query: str) -> List[Dict]:
        """Search all memory."""
        return self.memory.recall(query)

    async def get_user_profile(self) -> str:
        """Get everything known about the user."""
        return self.memory.get_user_context() or "I haven't learned anything about you yet. Tell me about yourself!"
    
    # webs automation tasks
    async def take_test(self, url: str) -> Dict[str, Any]:
        """
        Take an online test.
        
        Args:
            url: Test URL
            
        Returns:
            Test results
        """
        logger.info(f"Starting test at: {url}")
        
        self._set_state(AgentState.EXECUTING)
        
        try:
            if not self.test_taker:
                self.test_taker = TestTaker()
            
            # Set up progress callback
            self.test_taker.on_progress = lambda p: logger.info(
                f"Test progress: {p.questions_answered} questions answered"
            )
            
            result = await self.test_taker.take_test(url)
            
            await self.voice.speak(f"Test completed. Answered {result['questions_answered']} questions.")
            
            return result
            
        except Exception as e:
            logger.error(f"Test taking failed: {e}")
            await self.voice.speak("Sorry, I couldn't complete the test.")
            raise
        
        finally:
            self._set_state(AgentState.IDLE)
    
    async def research_topic(self, topic: str) -> str:
        """
        Research a topic.
        
        Args:
            topic: Research topic
            
        Returns:
            Research summary
        """
        logger.info(f"Researching: {topic}")
        
        self._set_state(AgentState.THINKING)
        
        try:
            if not self.researcher:
                self.researcher = WebResearcher()
            
            result = await self.researcher.research(topic, depth=3)
            
            # Speak summary
            await self.voice.speak(f"Here's what I found about {topic}: {result.summary}")
            
            return result.summary
            
        except Exception as e:
            logger.error(f"Research failed: {e}")
            await self.voice.speak("Sorry, I couldn't complete the research.")
            raise
        
        finally:
            self._set_state(AgentState.IDLE)


__all__ = ["AetherAgent", "AgentState"]