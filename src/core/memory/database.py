"""
SQLite database manager for episodic memory.
Handles task history, user preferences, and app shortcuts.
"""

import sqlite3
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import threading

from src.utils.logger import get_logger

logger = get_logger(__name__)


class Database:
    """Thread-safe SQLite database manager."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.db_path = Path("data/user_data.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._create_tables()
        self._initialized = True
        logger.info(f"Database ready: {self.db_path}")
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get thread-local database connection."""
        if not hasattr(self._local, 'connection') or self._local.connection is None:
            self._local.connection = sqlite3.connect(str(self.db_path))
            self._local.connection.row_factory = sqlite3.Row
            self._local.connection.execute("PRAGMA journal_mode=WAL")
            self._local.connection.execute("PRAGMA foreign_keys=ON")
        return self._local.connection
    
    def _create_tables(self):
        """Create all required tables."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # User preferences
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Task history
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_type TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'pending',
                result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            )
        """)
        
        # Conversation summaries
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                summary TEXT NOT NULL,
                topics TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # User facts (things learned about user)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                fact TEXT NOT NULL,
                confidence REAL DEFAULT 1.0,
                source TEXT DEFAULT 'conversation',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_verified TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # App shortcuts (learned from usage)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS app_shortcuts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_name TEXT NOT NULL UNIQUE,
                app_path TEXT,
                usage_count INTEGER DEFAULT 1,
                last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Test/Quiz history
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                questions_answered INTEGER DEFAULT 0,
                score TEXT,
                topic TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()
        logger.debug("Database tables created")
    
    # ============== PREFERENCES ==============
    
    def set_preference(self, key: str, value: Any):
        """Store a user preference."""
        conn = self._get_connection()
        conn.execute(
            "INSERT OR REPLACE INTO preferences (key, value, updated_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), datetime.now())
        )
        conn.commit()
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get a user preference."""
        conn = self._get_connection()
        row = conn.execute("SELECT value FROM preferences WHERE key = ?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
        return default
    
    def get_all_preferences(self) -> Dict[str, Any]:
        """Get all preferences."""
        conn = self._get_connection()
        rows = conn.execute("SELECT key, value FROM preferences").fetchall()
        return {row[0]: json.loads(row[1]) for row in rows}
    
    def delete_preference(self, key: str):
        """Delete a preference."""
        conn = self._get_connection()
        conn.execute("DELETE FROM preferences WHERE key = ?", (key,))
        conn.commit()
    
    # ============== TASK HISTORY ==============
    
    def add_task(self, task_type: str, description: str = "", status: str = "pending") -> int:
        """Add a task to history."""
        conn = self._get_connection()
        cursor = conn.execute(
            "INSERT INTO task_history (task_type, description, status) VALUES (?, ?, ?)",
            (task_type, description, status)
        )
        conn.commit()
        return cursor.lastrowid
    
    def update_task(self, task_id: int, status: str = None, result: str = None):
        """Update task status."""
        conn = self._get_connection()
        if status and result:
            conn.execute(
                "UPDATE task_history SET status = ?, result = ?, completed_at = ? WHERE id = ?",
                (status, result, datetime.now(), task_id)
            )
        elif status:
            conn.execute(
                "UPDATE task_history SET status = ?, completed_at = ? WHERE id = ?",
                (status, datetime.now(), task_id)
            )
        conn.commit()
    
    def get_recent_tasks(self, limit: int = 10) -> List[Dict]:
        """Get recent tasks."""
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT * FROM task_history ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    
    # ============== CONVERSATION SUMMARIES ==============
    
    def save_conversation_summary(self, summary: str, topics: List[str] = None):
        """Save a conversation summary."""
        conn = self._get_connection()
        conn.execute(
            "INSERT INTO conversation_summaries (summary, topics) VALUES (?, ?)",
            (summary, json.dumps(topics or []))
        )
        conn.commit()
    
    def get_recent_summaries(self, limit: int = 5) -> List[Dict]:
        """Get recent conversation summaries."""
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT * FROM conversation_summaries ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    
    # ============== USER FACTS ==============
    
    def add_user_fact(self, category: str, fact: str, confidence: float = 1.0, source: str = "conversation"):
        """Store a fact about the user."""
        conn = self._get_connection()
        conn.execute(
            "INSERT INTO user_facts (category, fact, confidence, source) VALUES (?, ?, ?, ?)",
            (category, fact, confidence, source)
        )
        conn.commit()
    
    def get_user_facts(self, category: str = None, limit: int = 20) -> List[Dict]:
        """Get facts about the user."""
        conn = self._get_connection()
        if category:
            rows = conn.execute(
                "SELECT * FROM user_facts WHERE category = ? ORDER BY confidence DESC LIMIT ?",
                (category, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM user_facts ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]
    
    def verify_user_fact(self, fact_id: int):
        """Mark a fact as recently verified."""
        conn = self._get_connection()
        conn.execute(
            "UPDATE user_facts SET last_verified = ? WHERE id = ?",
            (datetime.now(), fact_id)
        )
        conn.commit()
    
    # ============== APP SHORTCUTS ==============
    
    def record_app_usage(self, app_name: str, app_path: str = None):
        """Record or update app usage."""
        conn = self._get_connection()
        existing = conn.execute(
            "SELECT id, usage_count FROM app_shortcuts WHERE app_name = ?", (app_name,)
        ).fetchone()
        
        if existing:
            conn.execute(
                "UPDATE app_shortcuts SET usage_count = ?, last_used = ? WHERE id = ?",
                (existing[1] + 1, datetime.now(), existing[0])
            )
        else:
            conn.execute(
                "INSERT INTO app_shortcuts (app_name, app_path) VALUES (?, ?)",
                (app_name, app_path)
            )
        conn.commit()
    
    def get_frequent_apps(self, limit: int = 10) -> List[Dict]:
        """Get most used apps."""
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT * FROM app_shortcuts ORDER BY usage_count DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    
    # ============== TEST HISTORY ==============
    
    def save_test_result(self, url: str, questions_answered: int, score: str = None, topic: str = None):
        """Save test result."""
        conn = self._get_connection()
        conn.execute(
            "INSERT INTO test_history (url, questions_answered, score, topic) VALUES (?, ?, ?, ?)",
            (url, questions_answered, score, topic)
        )
        conn.commit()
    
    def get_test_history(self, limit: int = 10) -> List[Dict]:
        """Get test history."""
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT * FROM test_history ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    
    # ============== UTILITY ==============
    
    def close(self):
        """Close all connections."""
        if hasattr(self._local, 'connection') and self._local.connection:
            self._local.connection.close()
            self._local.connection = None
    
    def clear_all(self):
        """Clear all data (dangerous!)."""
        conn = self._get_connection()
        tables = ['preferences', 'task_history', 'conversation_summaries', 
                  'user_facts', 'app_shortcuts', 'test_history']
        for table in tables:
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
        logger.warning("All database tables cleared")


__all__ = ["Database"]