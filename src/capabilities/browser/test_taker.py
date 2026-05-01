"""
FINAL TEST TAKER - Production ready.
One file that handles everything.
"""

import asyncio
import random
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from enum import Enum

from src.capabilities.browser.playwright_manager import PlaywrightManager
from src.capabilities.browser.smart_extractor import SmartExtractor, ExtractedQuestion
from src.capabilities.browser.answer_finder import AnswerFinder, AnswerResult
from src.utils.logger import get_logger

logger = get_logger(__name__)


class TestState(Enum):
    IDLE = "idle"
    EXTRACTING = "extracting"
    ANSWERING = "answering"
    NAVIGATING = "navigating"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class TestProgress:
    total_attempted: int = 0
    total_answered: int = 0
    last_answer: str = ''


class TestTaker:
    """Final production test taker."""
    
    def __init__(self):
        self.browser = PlaywrightManager()
        self.extractor = SmartExtractor()
        self.finder = AnswerFinder()
        self.state = TestState.IDLE
        self.progress = TestProgress()
        self._stop = False
        
        self.on_question: Optional[Callable] = None
        self.on_answer: Optional[Callable] = None
        self.on_progress: Optional[Callable] = None
        self.on_complete: Optional[Callable] = None
        
        logger.info("TestTaker ready")
    
    async def take_test(self, url: str, max_questions: int = 0) -> Dict[str, Any]:
        logger.info(f"Starting: {url}")
        self._stop = False
        self.progress = TestProgress()
        
        try:
            await self.browser.navigate(url)
            await self._delay(1, 2)
            
            while not self._stop:
                if max_questions > 0 and self.progress.total_answered >= max_questions:
                    break
                
                # Try click View Answer (ExamVeda style)
                await self.browser.click_view_answer()
                await self._delay(0.3, 0.8)
                
                # Extract questions
                self.state = TestState.EXTRACTING
                questions = await self.extractor.extract(await self.browser.get_page())
                
                if not questions:
                    logger.info("No questions found, trying next page...")
                    if not await self.browser.click_next():
                        break
                    await self._delay(1, 2)
                    continue
                
                # Answer each question
                for q in questions:
                    if self._stop:
                        break
                    
                    self.progress.total_attempted += 1
                    
                    if self.on_question:
                        self.on_question(q)
                    
                    # Find answer
                    self.state = TestState.ANSWERING
                    answer = await self.finder.find(q.question_text, q.options)
                    
                    self.progress.last_answer = answer.answer
                    
                    if self.on_answer:
                        self.on_answer(answer)
                    
                    # Click the answer
                    clicked = await self._click_answer(q, answer)
                    
                    if clicked:
                        self.progress.total_answered += 1
                        logger.info(f"✅ {answer.answer} ({answer.source})")
                    else:
                        logger.warning(f"❌ Could not click: {answer.answer}")
                    
                    if self.on_progress:
                        self.on_progress(self.progress)
                    
                    await self._delay(0.3, 0.7)
                
                # Next page
                if not await self.browser.click_next():
                    break
                
                await self._delay(1, 2)
            
            self.state = TestState.COMPLETED
            result = {'answered': self.progress.total_answered, 'url': url}
            
            if self.on_complete:
                self.on_complete(result)
            
            logger.info(f"Done: {self.progress.total_answered} answers")
            return result
            
        except Exception as e:
            self.state = TestState.ERROR
            logger.error(f"Failed: {e}")
            raise
    
    async def _click_answer(self, q: ExtractedQuestion, a: AnswerResult) -> bool:
        page = await self.browser.get_page()
        
        # Method 1: Click by input value (W3Schools style)
        if q.site_type == 'w3schools' and q.option_values:
            for i, opt in enumerate(q.options):
                if a.answer.lower() in opt.lower():
                    if i < len(q.option_values):
                        try:
                            await page.click(f'input[name="{q.input_name}"][value="{q.option_values[i]}"]', timeout=2000)
                            return True
                        except:
                            pass
        
        # Method 2: Click label by text
        try:
            el = await page.get_by_text(a.answer, exact=False).first
            if el:
                await el.click(timeout=2000)
                return True
        except:
            pass
        
        # Method 3: Find and click radio
        try:
            # Find label containing answer, then click its associated radio
            result = await page.evaluate(f"""
                () => {{
                    const labels = document.querySelectorAll('label');
                    for (const label of labels) {{
                        if (label.innerText.includes('{a.answer[:30]}')) {{
                            const input = document.getElementById(label.getAttribute('for'));
                            if (input) {{
                                input.click();
                                return true;
                            }}
                            const innerInput = label.querySelector('input');
                            if (innerInput) {{
                                innerInput.click();
                                return true;
                            }}
                        }}
                    }}
                    return false;
                }}
            """)
            if result:
                return True
        except:
            pass
        
        return False
    
    async def _delay(self, a: float, b: float):
        await asyncio.sleep(random.uniform(a, b))
    
    def stop(self):
        self._stop = True
    
    async def close(self):
        await self.browser.stop()


__all__ = ["TestTaker", "TestState", "TestProgress", "ExtractedQuestion", "AnswerResult"]