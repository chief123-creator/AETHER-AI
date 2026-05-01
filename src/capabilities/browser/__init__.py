"""
Browser automation capabilities.
"""

from src.capabilities.browser.playwright_manager import PlaywrightManager
from src.capabilities.browser.test_taker import TestTaker, TestState, TestProgress
from src.capabilities.browser.web_researcher import WebResearcher, ResearchResult
from src.capabilities.browser.answer_finder import AnswerFinder, AnswerResult

__all__ = [
    "PlaywrightManager",
    "TestTaker", "TestState", "TestProgress",
    "WebResearcher", "ResearchResult",
    "AnswerFinder", "AnswerResult",
]