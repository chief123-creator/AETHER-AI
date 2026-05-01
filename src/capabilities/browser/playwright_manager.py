"""
Playwright browser manager - FINAL VERSION.
"""

import asyncio
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class PlaywrightManager:
    
    def __init__(self):
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        
    async def start(self) -> Page:
        if self._page:
            return self._page
        
        logger.info("Starting browser...")
        self._playwright = await async_playwright().start()
        
        self._browser = await self._playwright.chromium.launch(
            headless=config.config.browser.headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
            ]
        )
        
        self._context = await self._browser.new_context(
            viewport={'width': 1280, 'height': 720},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'
        )
        
        await self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            window.chrome = {runtime: {}};
        """)
        
        self._page = await self._context.new_page()
        logger.info("Browser started")
        return self._page
    
    async def stop(self):
        logger.info("Stopping browser...")
        try:
            if self._page: await self._page.close()
            if self._context: await self._context.close()
            if self._browser: await self._browser.close()
            if self._playwright: await self._playwright.stop()
        except:
            pass
        self._page = self._context = self._browser = self._playwright = None
    
    async def navigate(self, url: str) -> Page:
        page = await self.get_page()
        logger.info(f"Navigating to: {url}")
        try:
            await page.goto(url, wait_until='domcontentloaded', timeout=15000)
        except:
            await page.goto(url, wait_until='commit', timeout=10000)
        await asyncio.sleep(2)
        return page
    
    async def get_page(self) -> Page:
        if not self._page:
            await self.start()
        return self._page
    
    async def click_next(self) -> bool:
        page = await self.get_page()
        selectors = [
            "button:has-text('Next')", "input[value='Next']",
            "a:has-text('Next')", "button:has-text('Continue')",
            ".next-button", "#next", "a:has-text('›')",
        ]
        for sel in selectors:
            try:
                el = await page.wait_for_selector(sel, timeout=1000)
                if el and await el.is_visible():
                    await el.click()
                    logger.debug(f"Clicked: {sel}")
                    return True
            except:
                continue
        return False
    
    async def click_view_answer(self) -> bool:
        page = await self.get_page()
        selectors = [
            "button:has-text('View Answer')", "a:has-text('View Answer')",
            "button:has-text('Show Answer')", ".view-answer",
        ]
        for sel in selectors:
            try:
                buttons = await page.query_selector_all(sel)
                for btn in buttons:
                    if await btn.is_visible():
                        await btn.click()
                        return True
            except:
                continue
        return False
    
    async def click_answer_by_text(self, answer_text: str) -> bool:
        page = await self.get_page()
        try:
            el = await page.get_by_text(answer_text, exact=False).first
            if el:
                await el.click(timeout=3000)
                return True
        except:
            pass
        return False
    
    async def click_answer_by_value(self, name: str, value: str) -> bool:
        page = await self.get_page()
        try:
            await page.click(f'input[name="{name}"][value="{value}"]', timeout=3000)
            return True
        except:
            pass
        return False

__all__ = ["PlaywrightManager"]