"""
Short-term memory buffer.
Maintains recent conversation history.
"""

from typing import List, Optional
from collections import deque

from src.tools.llm.base import Message, MessageRole
from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ShortTermMemory:
    """In-memory conversation buffer."""
    
    def __init__(self):
        self.max_size = config.config.memory.max_conversation_length
        self._buffer: deque[Message] = deque(maxlen=self.max_size)
        self._context: Optional[str] = None  # Current conversation context
        logger.info(f"ShortTermMemory ready (max: {self.max_size})")
    
    def add(self, role: MessageRole, content: str):
        """Add a message to the buffer."""
        message = Message(role=role, content=content)
        self._buffer.append(message)
    
    def add_user(self, content: str):
        """Add user message."""
        self.add(MessageRole.USER, content)
    
    def add_assistant(self, content: str):
        """Add assistant message."""
        self.add(MessageRole.ASSISTANT, content)
    
    def add_system(self, content: str):
        """Add system message."""
        self.add(MessageRole.SYSTEM, content)
    
    def get_all(self) -> List[Message]:
        """Get all messages in buffer."""
        return list(self._buffer)
    
    def get_last(self, n: int = None) -> List[Message]:
        """Get last n messages."""
        messages = list(self._buffer)
        if n:
            return messages[-n:]
        return messages
    
    def get_user_messages(self) -> List[str]:
        """Get only user messages."""
        return [m.content for m in self._buffer if m.role == MessageRole.USER]
    
    def get_assistant_messages(self) -> List[str]:
        """Get only assistant messages."""
        return [m.content for m in self._buffer if m.role == MessageRole.ASSISTANT]
    
    def get_conversation_text(self) -> str:
        """Get full conversation as formatted text."""
        lines = []
        for m in self._buffer:
            role_name = m.role.value.capitalize()
            lines.append(f"{role_name}: {m.content}")
        return "\n".join(lines)
    
    def set_context(self, context: str):
        """Set the current conversation context/topic."""
        self._context = context
    
    def get_context(self) -> Optional[str]:
        """Get current conversation context."""
        return self._context
    
    def summarize_for_prompt(self, max_chars: int = 1000) -> str:
        """Create a condensed version for prompts."""
        messages = list(self._buffer)
        if not messages:
            return "No conversation history."
        
        # If short enough, return full
        full_text = self.get_conversation_text()
        if len(full_text) <= max_chars:
            return full_text
        
        # Otherwise, keep last N messages that fit
        result = []
        current_length = 0
        
        for m in reversed(messages):
            text = f"{m.role.value}: {m.content}\n"
            if current_length + len(text) > max_chars:
                break
            result.insert(0, text)
            current_length += len(text)
        
        return "..." + "".join(result) if current_length < len(full_text) else "".join(result)
    
    def clear(self):
        """Clear the buffer."""
        self._buffer.clear()
        self._context = None
    
    @property
    def size(self) -> int:
        return len(self._buffer)
    
    @property
    def is_empty(self) -> bool:
        return len(self._buffer) == 0
    
    def to_dict(self) -> dict:
        """Serialize for storage."""
        return {
            'messages': [{'role': m.role.value, 'content': m.content} for m in self._buffer],
            'context': self._context
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ShortTermMemory':
        """Restore from serialized data."""
        memory = cls()
        for m in data.get('messages', []):
            memory.add(MessageRole(m['role']), m['content'])
        memory._context = data.get('context')
        return memory


__all__ = ["ShortTermMemory"]