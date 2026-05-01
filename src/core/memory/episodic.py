"""
Episodic memory - records task history, test results, and events.
Uses SQLite via Database class.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime

from src.core.memory.database import Database
from src.utils.logger import get_logger

logger = get_logger(__name__)


class EpisodicMemory:
    """Records and retrieves past events and tasks."""
    
    def __init__(self):
        self.db = Database()
        logger.info("EpisodicMemory ready")
    
    # ============== TASKS ==============
    
    def record_task(self, task_type: str, description: str = "", status: str = "pending") -> int:
        """Record a new task."""
        task_id = self.db.add_task(task_type, description, status)
        logger.debug(f"Task recorded: {task_type} (id: {task_id})")
        return task_id
    
    def complete_task(self, task_id: int, result: str = None):
        """Mark a task as completed."""
        self.db.update_task(task_id, status="completed", result=result)
        logger.debug(f"Task completed: {task_id}")
    
    def fail_task(self, task_id: int, error: str = None):
        """Mark a task as failed."""
        self.db.update_task(task_id, status="failed", result=error)
        logger.debug(f"Task failed: {task_id}")
    
    def get_recent_activity(self, limit: int = 10) -> List[Dict]:
        """Get recent task history."""
        return self.db.get_recent_tasks(limit)
    
    # ============== CONVERSATION LOGS ==============
    
    def save_conversation(self, summary: str, topics: List[str] = None):
        """Save a conversation summary."""
        self.db.save_conversation_summary(summary, topics)
    
    def get_past_conversations(self, limit: int = 5) -> List[Dict]:
        """Get past conversation summaries."""
        return self.db.get_recent_summaries(limit)
    
    # ============== USER FACTS ==============
    
    def learn_about_user(self, category: str, fact: str, confidence: float = 1.0):
        """Learn a new fact about the user."""
        self.db.add_user_fact(category, fact, confidence)
        logger.info(f"Learned about user: [{category}] {fact[:50]}...")
    
    def recall_about_user(self, category: str = None) -> List[Dict]:
        """Recall facts about the user."""
        return self.db.get_user_facts(category)
    
    # ============== PREFERENCES ==============
    
    def set_preference(self, key: str, value: Any):
        """Store a user preference."""
        self.db.set_preference(key, value)
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get a user preference."""
        return self.db.get_preference(key, default)
    
    def get_all_preferences(self) -> Dict:
        """Get all preferences."""
        return self.db.get_all_preferences()
    
    # ============== APP USAGE ==============
    
    def record_app_launch(self, app_name: str):
        """Record that an app was launched."""
        self.db.record_app_usage(app_name)
    
    def get_favorite_apps(self) -> List[Dict]:
        """Get frequently used apps."""
        return self.db.get_frequent_apps()
    
    # ============== TEST HISTORY ==============
    
    def record_test(self, url: str, questions_answered: int, score: str = None, topic: str = None):
        """Record a test attempt."""
        self.db.save_test_result(url, questions_answered, score, topic)
    
    def get_test_history(self) -> List[Dict]:
        """Get test history."""
        return self.db.get_test_history()
    
    # ============== UTILITY ==============
    
    def get_daily_summary(self) -> Dict:
        """Get summary of today's activity."""
        tasks = self.get_recent_activity(20)
        today = datetime.now().date()
        
        today_tasks = [t for t in tasks 
                      if datetime.fromisoformat(str(t['created_at'])).date() == today]
        
        return {
            'date': str(today),
            'tasks_completed': len([t for t in today_tasks if t['status'] == 'completed']),
            'tasks_total': len(today_tasks),
            'recent_activity': today_tasks[:5]
        }


__all__ = ["EpisodicMemory"]