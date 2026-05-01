"""
Tiered answer finder - FINAL VERSION.
Cache → Web Search → Groq LLM
"""

import asyncio
import json
import hashlib
from pathlib import Path
from typing import List, Optional, Dict
from dataclasses import dataclass

from src.tools.llm.factory import LLMFactory
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AnswerResult:
    answer: str
    confidence: float
    source: str
    reasoning: str = ''


class AnswerFinder:
    
    def __init__(self):
        self.llm = LLMFactory.get_default()
        self.cache_dir = Path("data/cache/answers")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache = self._load_cache()
        logger.info(f"AnswerFinder ready (cache: {len(self.cache)})")
    
    def _load_cache(self) -> Dict:
        f = self.cache_dir / "cache.json"
        if f.exists():
            try: return json.load(open(f))
            except: pass
        return {}
    
    def _save_cache(self):
        if len(self.cache) > 500:
            self.cache = dict(list(self.cache.items())[-500:])
        json.dump(self.cache, open(self.cache_dir / "cache.json", 'w'), indent=2)
    
    def _key(self, q: str) -> str:
        return hashlib.md5(q.lower().strip().encode()).hexdigest()
    
    async def find(self, question: str, options: List[str] = None) -> AnswerResult:
        # Tier 1: Cache
        key = self._key(question)
        if key in self.cache:
            cached = self.cache[key]['answer']
            if options:
                for opt in options:
                    if cached.lower() in opt.lower():
                        logger.info("✅ Cache hit")
                        return AnswerResult(answer=opt, confidence=0.9, source='cache')
            else:
                return AnswerResult(answer=cached, confidence=0.9, source='cache')
        
        # Tier 2: Web search
        try:
            result = await self._search(question, options)
            if result and result.confidence > 0.5:
                self.cache[key] = {'answer': result.answer}
                self._save_cache()
                return result
        except Exception as e:
            logger.debug(f"Search failed: {e}")
        
        # Tier 3: LLM
        result = await self._ask_llm(question, options)
        self.cache[key] = {'answer': result.answer}
        self._save_cache()
        if len(self.cache) % 10 == 0:
            self._save_cache()
        return result
    
    async def _search(self, question: str, options: List[str]) -> Optional[AnswerResult]:
        try:
            from duckduckgo_search import DDGS
            loop = asyncio.get_event_loop()
            
            def _do():
                scores = {opt: 0 for opt in options}
                with DDGS() as ddgs:
                    for r in ddgs.text(question, max_results=5):
                        txt = (r.get('body','') + r.get('title','')).lower()
                        for opt in options:
                            if opt.lower() in txt:
                                scores[opt] += 1
                best = max(scores, key=scores.get)
                if scores[best] > 0:
                    return best, scores[best]
                return None, 0
            
            best, score = await loop.run_in_executor(None, _do)
            if best and score > 0:
                return AnswerResult(answer=best, confidence=min(0.8, score/5), source='search')
        except:
            pass
        return None
    
    async def _ask_llm(self, question: str, options: List[str] = None) -> AnswerResult:
        if options:
            opts = "\n".join(f"{chr(65+i)}. {o}" for i, o in enumerate(options))
            prompt = f"Answer with ONLY the letter:\n\nQ: {question[:300]}\n\n{opts}\n\nAnswer:"
        else:
            prompt = f"Answer concisely: {question[:300]}"
        
        try:
            resp = await self.llm.generate(
                messages=[self.llm.create_message("user", prompt)],
                temperature=0.1,
                max_tokens=20
            )
            answer = resp.content.strip()
            
            if options and len(answer) == 1 and answer.upper() in 'ABCDEFGH':
                idx = ord(answer.upper()) - 65
                if 0 <= idx < len(options):
                    return AnswerResult(answer=options[idx], confidence=0.85, source='llm')
            
            # Find best matching option
            for opt in options or []:
                if opt.lower() in answer.lower():
                    return AnswerResult(answer=opt, confidence=0.8, source='llm')
            
            return AnswerResult(answer=options[0] if options else answer, confidence=0.4, source='llm')
        except Exception as e:
            logger.error(f"LLM failed: {e}")
            return AnswerResult(answer=options[0] if options else "Unknown", confidence=0.1, source='llm')


__all__ = ["AnswerFinder", "AnswerResult"]