"""
Long-term memory using ChromaDB.
Stores facts, knowledge, and searchable conversation embeddings.
"""

import asyncio
from typing import List, Dict, Optional, Any
from pathlib import Path
from datetime import datetime
import chromadb
from chromadb.config import Settings

from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class LongTermMemory:
    """Vector database for long-term knowledge storage."""
    
    def __init__(self):
        self.persist_dir = Path(config.config.memory.chroma_persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Collections
        self._conversations = self._get_or_create("conversations")
        self._knowledge = self._get_or_create("knowledge")
        self._user_facts = self._get_or_create("user_facts")
        
        logger.info(f"LongTermMemory ready ({self._count_total()} total entries)")
    
    def _get_or_create(self, name: str):
        """Get or create a collection."""
        try:
            return self._client.get_collection(name)
        except:
            return self._client.create_collection(name)
    
    def _count_total(self) -> int:
        """Count total entries across collections."""
        try:
            return (self._conversations.count() + 
                   self._knowledge.count() + 
                   self._user_facts.count())
        except:
            return 0
    
    # ============== CONVERSATIONS ==============
    
    def store_conversation(self, conversation_id: str, text: str, metadata: Dict = None):
        """Store a conversation for later retrieval."""
        try:
            self._conversations.add(
                documents=[text],
                metadatas=[metadata or {}],
                ids=[f"conv_{conversation_id}_{datetime.now().timestamp()}"]
            )
            logger.debug(f"Stored conversation: {conversation_id}")
        except Exception as e:
            logger.error(f"Failed to store conversation: {e}")
    
    def search_conversations(self, query: str, k: int = None) -> List[Dict]:
        """Search past conversations."""
        k = k or config.config.memory.vector_search_k
        try:
            results = self._conversations.query(query_texts=[query], n_results=k)
            return self._format_results(results)
        except Exception as e:
            logger.error(f"Conversation search failed: {e}")
            return []
    
    # ============== KNOWLEDGE ==============
    
    def store_knowledge(self, topic: str, content: str, source: str = "conversation"):
        """Store general knowledge."""
        try:
            self._knowledge.add(
                documents=[content],
                metadatas=[{'topic': topic, 'source': source, 'timestamp': str(datetime.now())}],
                ids=[f"knowledge_{datetime.now().timestamp()}"]
            )
            logger.debug(f"Stored knowledge: {topic}")
        except Exception as e:
            logger.error(f"Failed to store knowledge: {e}")
    
    def search_knowledge(self, query: str, k: int = None) -> List[Dict]:
        """Search stored knowledge."""
        k = k or config.config.memory.vector_search_k
        try:
            results = self._knowledge.query(query_texts=[query], n_results=k)
            return self._format_results(results)
        except Exception as e:
            logger.error(f"Knowledge search failed: {e}")
            return []
    
    # ============== USER FACTS ==============
    
    def store_user_fact(self, fact: str, category: str = "general"):
        """Store a fact about the user."""
        try:
            self._user_facts.add(
                documents=[fact],
                metadatas=[{'category': category, 'timestamp': str(datetime.now())}],
                ids=[f"fact_{datetime.now().timestamp()}"]
            )
            logger.debug(f"Stored user fact: {fact[:50]}...")
        except Exception as e:
            logger.error(f"Failed to store user fact: {e}")
    
    def search_user_facts(self, query: str, k: int = None) -> List[Dict]:
        """Search facts about the user."""
        k = k or config.config.memory.vector_search_k
        try:
            results = self._user_facts.query(query_texts=[query], n_results=k)
            return self._format_results(results)
        except Exception as e:
            logger.error(f"User fact search failed: {e}")
            return []
    
    def get_user_context(self) -> str:
        """Get all relevant user context for prompts."""
        try:
            facts = self.search_user_facts("preferences interests facts", k=20)
            if facts:
                fact_texts = [f['document'] for f in facts if f.get('document')]
                return "Known user information:\n" + "\n".join(f"- {f}" for f in fact_texts)
        except:
            pass
        return ""
    
    # ============== UTILITY ==============
    
    def _format_results(self, results: Dict) -> List[Dict]:
        """Format ChromaDB results into clean list."""
        formatted = []
        
        documents = results.get('documents', [[]])[0]
        metadatas = results.get('metadatas', [[]])[0]
        distances = results.get('distances', [[]])[0]
        
        for doc, meta, dist in zip(documents, metadatas, distances):
            formatted.append({
                'document': doc,
                'metadata': meta,
                'relevance': 1.0 - min(dist, 1.0) if dist else 0.0
            })
        
        return formatted
    
    def clear_collection(self, name: str):
        """Clear a specific collection."""
        try:
            self._client.delete_collection(name)
            setattr(self, f"_{name}", self._get_or_create(name))
            logger.info(f"Cleared collection: {name}")
        except Exception as e:
            logger.error(f"Failed to clear {name}: {e}")
    
    def clear_all(self):
        """Clear all long-term memory."""
        for name in ['conversations', 'knowledge', 'user_facts']:
            self.clear_collection(name)
        logger.warning("All long-term memory cleared")
    
    def get_stats(self) -> Dict:
        """Get memory statistics."""
        return {
            'conversations': self._conversations.count(),
            'knowledge': self._knowledge.count(),
            'user_facts': self._user_facts.count(),
            'total': self._count_total()
        }


__all__ = ["LongTermMemory"]