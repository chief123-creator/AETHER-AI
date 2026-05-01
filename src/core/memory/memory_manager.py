"""
Unified memory manager.
Orchestrates short-term, long-term, and episodic memory.
"""

from typing import List, Dict, Optional, Any
import asyncio
from datetime import datetime

from src.core.memory.short_term import ShortTermMemory
from src.core.memory.long_term import LongTermMemory
from src.core.memory.episodic import EpisodicMemory
from src.tools.llm.base import MessageRole
from src.utils.logger import get_logger

logger = get_logger(__name__)


class MemoryManager:
    """
    Unified memory manager.
    
    Short-term: Current conversation (RAM)
    Long-term: Past conversations & knowledge (ChromaDB)
    Episodic: Tasks, preferences, facts (SQLite)
    """
    
    def __init__(self):
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory()
        self.episodic = EpisodicMemory()
        
        logger.info(f"MemoryManager ready (LT: {self.long_term._count_total()} vectors)")
    
    # ============== CONVERSATION ==============
    
    def remember_message(self, role: MessageRole, content: str):
        """Add a message to short-term memory."""
        self.short_term.add(role, content)
    
    def get_conversation_context(self, max_messages: int = None) -> List:
        """Get recent conversation for LLM context."""
        return self.short_term.get_last(max_messages)
    
    def summarize_and_store(self):
        """Summarize current conversation and store in long-term memory."""
        conversation_text = self.short_term.get_conversation_text()
        
        if len(conversation_text) > 100:
            # Extract key topics
            user_messages = self.short_term.get_user_messages()
            topics = list(set(" ".join(user_messages).split()[:10]))
            
            # Store in episodic
            self.episodic.save_conversation(
                summary=conversation_text[:500],
                topics=topics
            )
            
            # Store in long-term
            self.long_term.store_conversation(
                conversation_id=str(datetime.now().timestamp()),
                text=conversation_text[:1000],
                metadata={'topics': ','.join(topics)}
            )
            
            logger.info("Conversation summarized and stored")
    
    def clear_conversation(self):
        """Clear current conversation."""
        self.summarize_and_store()  # Save before clearing
        self.short_term.clear()
    
    # ============== KNOWLEDGE ==============
    
    def learn(self, topic: str, content: str, source: str = "conversation"):
        """Store new knowledge."""
        self.long_term.store_knowledge(topic, content, source)
    
    def recall(self, query: str, k: int = 5) -> List[Dict]:
        """Search everything for relevant information."""
        # Search all collections
        conv_results = self.long_term.search_conversations(query, k)
        knowledge_results = self.long_term.search_knowledge(query, k)
        fact_results = self.long_term.search_user_facts(query, k)
        
        # Combine and sort by relevance
        all_results = conv_results + knowledge_results + fact_results
        all_results.sort(key=lambda x: x.get('relevance', 0), reverse=True)
        
        return all_results[:k]
    
    def get_user_context(self) -> str:
        """Get personal context about the user for prompts."""
        # From long-term memory
        lt_context = self.long_term.get_user_context()
        
        # From episodic memory (SQLite)
        facts = self.episodic.recall_about_user()
        preferences = self.episodic.get_all_preferences()
        
        parts = []
        
        if lt_context:
            parts.append(lt_context)
        
        if facts:
            fact_texts = [f"- {f['fact']}" for f in facts[:10]]
            parts.append("Stored facts:\n" + "\n".join(fact_texts))
        
        if preferences:
            pref_texts = [f"- {k}: {v}" for k, v in list(preferences.items())[:5]]
            parts.append("Preferences:\n" + "\n".join(pref_texts))
        
        return "\n\n".join(parts) if parts else ""
    
    # ============== TASKS ==============
    
    def start_task(self, task_type: str, description: str = "") -> int:
        """Record start of a task."""
        return self.episodic.record_task(task_type, description)
    
    def complete_task(self, task_id: int, result: str = None):
        """Record task completion."""
        self.episodic.complete_task(task_id, result)
    
    # ============== USER LEARNING ==============
    
    def learn_about_user(self, fact: str, category: str = "general"):
        """Learn something about the user."""
        self.long_term.store_user_fact(fact, category)
        self.episodic.learn_about_user(category, fact)
    
    def extract_facts_from_message(self, message: str):
        """
        Extract potential facts about the user from a message.
        Simple pattern matching - can be enhanced with LLM.
        """
        patterns = {
            'name': ['my name is', "i'm", 'call me'],
            'occupation': ['i work as', 'i am a', "i'm a", 'my job is'],
            'location': ['i live in', 'i am from', "i'm from", 'my location is'],
            'interest': ['i like', 'i love', 'i enjoy', 'my hobby'],
            'skill': ['i know', 'i can', 'i am good at'],
        }
        
        message_lower = message.lower()
        
        for category, indicators in patterns.items():
            for indicator in indicators:
                if indicator in message_lower:
                    # Extract the rest of the sentence
                    idx = message_lower.find(indicator) + len(indicator)
                    fact = message[idx:].strip().rstrip('.').strip()
                    if fact and len(fact) > 1:
                        self.learn_about_user(fact, category)
                        logger.info(f"Extracted fact: [{category}] {fact}")
                        break
    
    # ============== STATS ==============
    
    def get_stats(self) -> Dict:
        """Get comprehensive memory stats."""
        return {
            'short_term_messages': self.short_term.size,
            'long_term_vectors': self.long_term.get_stats(),
            'episodic_tasks': len(self.episodic.get_recent_activity(1000)),
            'user_facts': len(self.episodic.recall_about_user()),
            'daily_summary': self.episodic.get_daily_summary()
        }
    
    def clear_all(self):
        """Clear all memory (dangerous!)."""
        self.short_term.clear()
        self.long_term.clear_all()
        # Episodic clear handled by Database
        logger.warning("All memory cleared")


__all__ = ["MemoryManager"]