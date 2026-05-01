"""
Web research capabilities using DuckDuckGo and LLM.
"""

from typing import List, Optional
from dataclasses import dataclass

from src.tools.llm.factory import LLMFactory
from src.tools.search.duckduckgo_search import DuckDuckGoSearch
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ResearchResult:
    """Result from web research."""
    query: str
    summary: str
    sources: List[str]
    confidence: float = 0.7


class WebResearcher:
    """
    Web researcher using DuckDuckGo search and LLM analysis.
    """
    
    def __init__(self):
        self.llm = LLMFactory.get_default()
        self.search = DuckDuckGoSearch()
        logger.info("WebResearcher initialized")
    
    async def research(
        self,
        query: str,
        max_results: int = 5
    ) -> ResearchResult:
        """
        Research a topic using web search and LLM.
        
        Args:
            query: Research query
            max_results: Maximum search results to use
            
        Returns:
            ResearchResult with summary and sources
        """
        try:
            # Search for results
            results = await self.search.search(query, max_results=max_results)
            
            if not results:
                logger.warning(f"No search results for: {query}")
                return ResearchResult(
                    query=query,
                    summary="No results found",
                    sources=[],
                    confidence=0.0
                )
            
            # Extract snippets and sources
            snippets = []
            sources = []
            for r in results:
                snippets.append(f"{r['title']}: {r['snippet']}")
                sources.append(r.get('link', ''))
            
            # Create context for LLM
            context = "\n".join(snippets)
            
            # Ask LLM to summarize
            from src.tools.llm.base import MessageRole
            response = await self.llm.generate(
                messages=[
                    self.llm.create_message(
                        MessageRole.USER,
                        f"Summarize the following search results about: {query}\n\n{context}\n\nProvide a concise summary."
                    )
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            return ResearchResult(
                query=query,
                summary=response.content,
                sources=sources,
                confidence=0.8
            )
            
        except Exception as e:
            logger.error(f"Web research failed: {e}")
            return ResearchResult(
                query=query,
                summary=f"Research failed: {str(e)}",
                sources=[],
                confidence=0.0
            )


__all__ = ["WebResearcher", "ResearchResult"]
