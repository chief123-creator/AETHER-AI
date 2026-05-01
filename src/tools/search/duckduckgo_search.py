"""
DuckDuckGo search integration (free, no API key).
"""

import asyncio
from typing import List, Dict, Any, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)


class DuckDuckGoSearch:
    """
    Free web search using DuckDuckGo.
    No API key required.
    """
    
    def __init__(self):
        self._ddgs = None
        self._initialize()
        logger.info("DuckDuckGoSearch initialized")
    
    def _initialize(self):
        """Initialize DDGS with error handling."""
        try:
            from duckduckgo_search import DDGS
            self._ddgs = DDGS()
        except ImportError:
            logger.error("duckduckgo-search not installed. Run: pip install duckduckgo-search")
            self._ddgs = None
        except Exception as e:
            logger.error(f"Failed to initialize DuckDuckGo: {e}")
            self._ddgs = None
    
    async def search(
        self,
        query: str,
        max_results: int = 5,
        region: str = "wt-wt"
    ) -> List[Dict[str, str]]:
        """
        Search DuckDuckGo.
        
        Args:
            query: Search query
            max_results: Maximum results to return
            region: Region code (wt-wt for worldwide)
            
        Returns:
            List of results with title, snippet, link
        """
        if not self._ddgs:
            logger.warning("DuckDuckGo not available")
            return []
        
        try:
            loop = asyncio.get_event_loop()
            
            def _sync_search():
                results = []
                try:
                    for r in self._ddgs.text(query, region=region, max_results=max_results):
                        results.append({
                            'title': r.get('title', ''),
                            'snippet': r.get('body', ''),
                            'link': r.get('href', '')
                        })
                except Exception as e:
                    logger.error(f"DuckDuckGo search error: {e}")
                return results
            
            results = await loop.run_in_executor(None, _sync_search)
            
            logger.info(f"Search '{query[:50]}...' returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    async def search_and_summarize(
        self,
        query: str,
        max_results: int = 3
    ) -> str:
        """
        Search and return a summary of results.
        
        Args:
            query: Search query
            max_results: Number of results to include
            
        Returns:
            Summarized text
        """
        results = await self.search(query, max_results)
        
        if not results:
            return f"No results found for '{query}'"
        
        summary_parts = [f"Search results for '{query}':\n"]
        
        for i, r in enumerate(results, 1):
            summary_parts.append(f"{i}. {r['title']}")
            summary_parts.append(f"   {r['snippet'][:200]}...")
            summary_parts.append(f"   Link: {r['link']}\n")
        
        return '\n'.join(summary_parts)


# Also export as alias for compatibility
DuckDuckGoSearchClient = DuckDuckGoSearch

__all__ = ["DuckDuckGoSearch", "DuckDuckGoSearchClient"]