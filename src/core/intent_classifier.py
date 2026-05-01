"""
Intent classification for natural language commands.
Maps user input to system actions with smart prioritization.
"""

import re
import string
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass
from enum import Enum

from src.capabilities.system.system_manager import SystemAction
from src.utils.logger import get_logger

logger = get_logger(__name__)

# ... rest of file


class IntentType(Enum):
    """Types of user intents."""
    CHAT = "chat"
    SYSTEM_CONTROL = "system_control"
    VOICE_COMMAND = "voice_command"
    BROWSER = "browser"
    UNKNOWN = "unknown"


# Add to EXPLICIT_PATTERNS:
BROWSER_PATTERNS = {
    "take_test": [
        r"^(?:take|complete|do)(?:\s+the)?\s+(?:test|quiz|exam)",
        r"^(?:help me with|assist with)(?:\s+the)?\s+(?:test|quiz)",
        r"^(?:auto|automatically)\s+(?:complete|answer|take)\s+(?:test|quiz)",
    ],
    "research": [
        r"^(?:research|look up|find information about|search for)\s+(.+)",
        r"^(?:tell me about|what do you know about)\s+(.+)",
        r"^(?:summarize|explain)\s+(.+)",
    ],
}
@dataclass
class Intent:
    """Represents a parsed user intent."""
    type: IntentType
    action: Optional[SystemAction] = None
    parameters: Dict[str, Any] = None
    confidence: float = 1.0
    raw_text: str = ""
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = {}


class IntentClassifier:
    """
    Classifies user input into actionable intents.
    
    Features:
    - Pattern matching for explicit commands
    - Distinguishes questions from commands
    - Confidence scoring with threshold
    - Prevents false positives on questions
    """
    
    # Threshold for system control classification
    SYSTEM_CONFIDENCE_THRESHOLD = 0.75
    
    # Explicit command patterns (high confidence)
    EXPLICIT_PATTERNS = {
        SystemAction.VOLUME_UP: [
            r"^(?:increase|raise|turn up|up|higher|louder)(?:\s+the)?\s+volume$",
            r"^volume\s+(?:up|increase|raise|higher|louder)$",
            r"^make\s+it\s+louder$",
            r"^louder$",
        ],
        SystemAction.VOLUME_DOWN: [
            r"^(?:decrease|lower|turn down|down|softer|quieter)(?:\s+the)?\s+volume$",
            r"^volume\s+(?:down|decrease|lower|softer|quieter)$",
            r"^make\s+it\s+quieter$",
            r"^quieter$",
        ],
        SystemAction.VOLUME_MUTE: [
            r"^(?:mute|silence)(?:\s+the)?\s+volume$",
            r"^volume\s+(?:mute|off|silence)$",
            r"^mute$",
            r"^shut\s+up$",
        ],
        SystemAction.VOLUME_SET: [
            r"^set\s+volume\s+to\s+(\d+)(?:\s*%)?$",
            r"^volume\s+(\d+)(?:\s*%)?$",
        ],
        
        SystemAction.MEDIA_PLAY_PAUSE: [
            r"^(?:play|pause|resume)(?:\s+the)?\s+(?:music|song|media)$",
            r"^(?:play|pause)$",
            r"^toggle\s+play$",
        ],
        SystemAction.MEDIA_NEXT: [
            r"^(?:next|skip)(?:\s+the)?\s+(?:song|track|music)$",
            r"^next$",
            r"^skip$",
        ],
        SystemAction.MEDIA_PREVIOUS: [
            r"^(?:previous|last|back)(?:\s+the)?\s+(?:song|track|music)$",
            r"^previous$",
            r"^go\s+back$",
        ],
        SystemAction.MEDIA_STOP: [
            r"^stop(?:\s+the)?\s+(?:music|song|media|playback)$",
            r"^stop\s+playing$",
        ],
        
        SystemAction.BRIGHTNESS_UP: [
            r"^(?:increase|raise|brighten|up)(?:\s+the)?\s+brightness$",
            r"^brightness\s+(?:up|increase|raise)$",
            r"^brighter$",
        ],
        SystemAction.BRIGHTNESS_DOWN: [
            r"^(?:decrease|lower|dim|down)(?:\s+the)?\s+brightness$",
            r"^brightness\s+(?:down|decrease|lower|dim)$",
            r"^dimmer$",
        ],
        SystemAction.BRIGHTNESS_SET: [
            r"^set\s+brightness\s+to\s+(\d+)(?:\s*%)?$",
            r"^brightness\s+(\d+)(?:\s*%)?$",
        ],
        
        SystemAction.LAUNCH_APP: [
            r"^(?:open|launch|start|run)\s+(\w+(?:\s+\w+)*)$",
        ],
        
        # Memory commands
        "memory_stats": [
            r"^(?:show|what are|get).*memory stats",
            r"^what do you remember",
            r"^how much do you remember",
        ],
        "memory_search": [
            r"^(?:search|find|recall).*memory for (.+)",
            r"^(?:do you remember|recall) (.+)",
        ],
        "user_profile": [
            r"^(?:what do you know about me|tell me about me|my profile)",
            r"^(?:who am i|what have i told you)",
        ],
    }
    
    # Question indicators (these override system control)
    QUESTION_INDICATORS = [
        r"^(?:what|who|where|when|why|how|can|could|would|will|is|are|do|does|did|should|may|might)",
        r"\?$",
        r"^(?:tell|show|explain|describe|define)",
        r"^(?:i\s+(?:want|need|would like)\s+to\s+know)",
        r"^(?:what'?s|who'?s|where'?s|when'?s|why'?s|how'?s)",
    ]
    
    def __init__(self):
        self._compile_patterns()
        logger.info("IntentClassifier initialized with smart prioritization")
    
    def _compile_patterns(self):
        """Compile regex patterns for faster matching."""
        self._compiled_patterns = {}
        self._compiled_questions = []
        
        for action, patterns in self.EXPLICIT_PATTERNS.items():
            compiled = []
            for pattern in patterns:
                compiled.append(re.compile(pattern, re.IGNORECASE))
            self._compiled_patterns[action] = compiled
        
        for pattern in self.QUESTION_INDICATORS:
            self._compiled_questions.append(re.compile(pattern, re.IGNORECASE))
    
    def _is_question(self, text: str) -> bool:
        """
        Check if text appears to be a question or informational request.
        
        Args:
            text: Input text
            
        Returns:
            True if text is likely a question
        """
        text_lower = text.lower().strip()
        
        for pattern in self._compiled_questions:
            if pattern.search(text_lower):
                return True
        
        # Check for common question words anywhere
        question_words = {'what', 'who', 'where', 'when', 'why', 'how', 'can', 'could', 
                         'would', 'will', 'is', 'are', 'do', 'does', 'did', 'should'}
        
        words = set(text_lower.split())
        if words & question_words:
            return True
        
        return False
    
    def classify(self, text: str) -> Intent:
        """
        Classify user input into an intent.
        
        Args:
            text: User input text
            
        Returns:
            Classified Intent (defaults to CHAT for questions)
        """
        # Clean text thoroughly: lowercase, remove punctuation, normalize spaces
        text_clean = self._clean_text(text)
        text_lower = text_clean.lower().strip()
        
        logger.debug(f"Classifying: '{text_lower}' (original: '{text}')")
        
        # PRIORITY 1: Check if this is a question
        if self._is_question(text_lower):
            logger.debug(f"Detected as question: '{text[:50]}...'")
            return Intent(
                type=IntentType.CHAT,
                raw_text=text
            )
        
        # PRIORITY 2: Check for explicit system commands
        system_intent = self._detect_explicit_command(text_lower)
        if system_intent and system_intent.confidence >= self.SYSTEM_CONFIDENCE_THRESHOLD:
            logger.info(f"Detected system command: {system_intent.action.value}")
            return system_intent
        
        # PRIORITY 3: Default to chat
        logger.debug(f"No explicit command detected, routing to chat: '{text[:50]}...'")
        return Intent(
            type=IntentType.CHAT,
            raw_text=text
        )
    
    def _clean_text(self, text: str) -> str:
        """
        Clean text by removing punctuation and normalizing spaces.
        
        Args:
            text: Raw text
            
        Returns:
            Cleaned text
        """
        # Remove all punctuation except spaces
        text = re.sub(r'[^\w\s]', '', text)
        
        # Convert to lowercase
        text = text.lower()
        
        # Normalize spaces (remove extra spaces)
        text = ' '.join(text.split())
        
        return text
    
    def _detect_explicit_command(self, text: str) -> Optional[Intent]:
        """
        Detect explicit system commands.
        
        Args:
            text: Cleaned lowercase input text
            
        Returns:
            Intent if detected, None otherwise
        """
        best_match = None
        best_confidence = 0.0
        
        # First, check exact matches in common commands
        common_intent = self._check_common_commands(text, None, 0.0)
        if common_intent and common_intent.confidence >= 0.9:
            return common_intent
        
        # Then try pattern matching
        for action, patterns in self._compiled_patterns.items():
            for pattern in patterns:
                match = pattern.search(text)
                if match:
                    # Check match quality
                    match_text = match.group(0)
                    text_length = len(text)
                    match_length = len(match_text)
                    
                    # Calculate confidence based on how much of text is matched
                    if match_length == text_length:
                        confidence = 0.95  # Exact match
                    elif match_length >= text_length * 0.8:
                        confidence = 0.85  # Very close match
                    elif text.startswith(match_text):
                        confidence = 0.80  # Starts with command
                    else:
                        confidence = 0.70  # Partial match
                    
                    if confidence > best_confidence:
                        parameters = self._extract_parameters(action, match, text)
                        best_match = Intent(
                            type=IntentType.SYSTEM_CONTROL,
                            action=action,
                            parameters=parameters,
                            confidence=confidence,
                            raw_text=text
                        )
                        best_confidence = confidence
        
        # If no good match from patterns, try common commands again
        if not best_match or best_confidence < 0.7:
            best_match = self._check_common_commands(text, best_match, best_confidence)
        
        return best_match
    
    def _check_common_commands(self, text: str, current_match: Optional[Intent], current_confidence: float) -> Optional[Intent]:
        """
        Check for common command variations that might not match regex exactly.
        
        Args:
            text: Cleaned lowercase text
            current_match: Current best match
            current_confidence: Current confidence
            
        Returns:
            Improved intent or original
        """
        # Common launch commands
        launch_prefixes = ['open ', 'launch ', 'start ', 'run ']
        
        for prefix in launch_prefixes:
            if text.startswith(prefix):
                app_name = text[len(prefix):].strip()
                
                # Remove common suffixes
                app_name = re.sub(r'\s+(?:please|now|for me|app|application|browser)$', '', app_name)
                
                if app_name:
                    confidence = 0.9 if len(app_name) > 0 else 0.7
                    
                    if confidence > current_confidence:
                        logger.info(f"Detected launch command via prefix: '{app_name}'")
                        return Intent(
                            type=IntentType.SYSTEM_CONTROL,
                            action=SystemAction.LAUNCH_APP,
                            parameters={'app_name': app_name},
                            confidence=confidence,
                            raw_text=text
                        )
        
        # Common volume commands (including variations)
        volume_up_patterns = ['volume up', 'increase volume', 'raise volume', 'turn up volume', 'louder', 'up volume']
        volume_down_patterns = ['volume down', 'decrease volume', 'lower volume', 'turn down volume', 'quieter', 'down volume']
        mute_patterns = ['mute', 'silence', 'shut up', 'quiet', 'mute volume']
        
        if text in volume_up_patterns or any(text == p for p in volume_up_patterns):
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected volume up command: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.VOLUME_UP,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        if text in volume_down_patterns or any(text == p for p in volume_down_patterns):
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected volume down command: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.VOLUME_DOWN,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        if text in mute_patterns or any(text == p for p in mute_patterns):
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected mute command: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.VOLUME_MUTE,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        # Check for partial matches in volume commands
        if 'volume' in text:
            if 'up' in text or 'increase' in text or 'raise' in text or 'louder' in text:
                confidence = 0.85
                if confidence > current_confidence:
                    logger.info(f"Detected volume up via partial match: '{text}'")
                    return Intent(
                        type=IntentType.SYSTEM_CONTROL,
                        action=SystemAction.VOLUME_UP,
                        parameters={},
                        confidence=confidence,
                        raw_text=text
                    )
            elif 'down' in text or 'decrease' in text or 'lower' in text or 'quieter' in text:
                confidence = 0.85
                if confidence > current_confidence:
                    logger.info(f"Detected volume down via partial match: '{text}'")
                    return Intent(
                        type=IntentType.SYSTEM_CONTROL,
                        action=SystemAction.VOLUME_DOWN,
                        parameters={},
                        confidence=confidence,
                        raw_text=text
                    )
            elif 'mute' in text or 'silence' in text or 'quiet' in text:
                confidence = 0.85
                if confidence > current_confidence:
                    logger.info(f"Detected mute via partial match: '{text}'")
                    return Intent(
                        type=IntentType.SYSTEM_CONTROL,
                        action=SystemAction.VOLUME_MUTE,
                        parameters={},
                        confidence=confidence,
                        raw_text=text
                    )
        
        # Common media commands
        if text in ['play', 'pause', 'resume']:
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected media play/pause: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.MEDIA_PLAY_PAUSE,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        if text in ['next', 'skip', 'next track', 'next song']:
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected media next: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.MEDIA_NEXT,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        if text in ['previous', 'back', 'previous track', 'previous song']:
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected media previous: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.MEDIA_PREVIOUS,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        # Brightness commands
        if text in ['brightness up', 'increase brightness', 'brighter', 'up brightness']:
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected brightness up: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.BRIGHTNESS_UP,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        if text in ['brightness down', 'decrease brightness', 'dimmer', 'down brightness']:
            confidence = 0.95
            if confidence > current_confidence:
                logger.info(f"Detected brightness down: '{text}'")
                return Intent(
                    type=IntentType.SYSTEM_CONTROL,
                    action=SystemAction.BRIGHTNESS_DOWN,
                    parameters={},
                    confidence=confidence,
                    raw_text=text
                )
        
        return current_match
    
    def _extract_parameters(
        self,
        action: SystemAction,
        match: re.Match,
        text: str
    ) -> Dict[str, Any]:
        """
        Extract parameters from match.
        
        Args:
            action: System action
            match: Regex match
            text: Original text
            
        Returns:
            Parameters dictionary
        """
        params = {}
        
        if action == SystemAction.VOLUME_SET:
            try:
                value = int(match.group(1))
                params['level'] = min(1.0, max(0.0, value / 100.0))
            except (IndexError, ValueError):
                params['level'] = 0.5
                
        elif action == SystemAction.BRIGHTNESS_SET:
            try:
                value = int(match.group(1))
                params['level'] = min(100, max(0, value))
            except (IndexError, ValueError):
                params['level'] = 50
                
        elif action == SystemAction.LAUNCH_APP:
            app_name = match.group(1).strip()
            # Remove trailing "please" or "now"
            app_name = re.sub(r'\s+(?:please|now|for me)$', '', app_name, flags=re.IGNORECASE)
            params['app_name'] = app_name.lower()
            
        elif action in (SystemAction.VOLUME_UP, SystemAction.VOLUME_DOWN):
            step_match = re.search(r'(\d+)', text)
            if step_match:
                params['step'] = min(1.0, int(step_match.group(1)) / 100.0)
                
        elif action in (SystemAction.BRIGHTNESS_UP, SystemAction.BRIGHTNESS_DOWN):
            step_match = re.search(r'(\d+)', text)
            if step_match:
                params['step'] = min(50, int(step_match.group(1)))
        
        return params
    
    def get_suggestions(self, partial_text: str) -> List[str]:
        """
        Get command suggestions based on partial input.
        
        Args:
            partial_text: Partial user input
            
        Returns:
            List of suggested commands
        """
        suggestions = []
        partial_lower = partial_text.lower()
        
        # Check if it's a question - no command suggestions
        if self._is_question(partial_lower):
            return []
        
        common_commands = [
            "volume up",
            "volume down",
            "mute",
            "play",
            "pause",
            "next",
            "previous",
            "brightness up",
            "brightness down",
            "open chrome",
            "open notepad",
        ]
        
        for cmd in common_commands:
            if partial_lower in cmd or cmd.startswith(partial_lower):
                suggestions.append(cmd)
        
        return suggestions[:5]
    
    def should_use_system_control(self, text: str) -> bool:
        """
        Quick check if text should be treated as system control.
        
        Args:
            text: Input text
            
        Returns:
            True if likely a system command
        """
        if self._is_question(text):
            return False
        
        intent = self.classify(text)
        return intent.type == IntentType.SYSTEM_CONTROL
    
__all__ = ["IntentClassifier", "Intent", "IntentType"]