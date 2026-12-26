from .html import validate_url


class BrowserFetcher:
    def __init__(self, browser, timeout_ms: int = 30000):
        self.browser = browser
        self.timeout_ms = timeout_ms

    async def __call__(self, url: str) -> str:
        validate_url(url)
        page = await self.browser.new_page()
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            if response is not None and response.status >= 400:
                raise ValueError(f"HTTP {response.status}")
            return await page.content()
        finally:
            await page.close()
