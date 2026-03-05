"""Layer 1 - Input Capture: Browser control via Playwright"""
from playwright.sync_api import sync_playwright
import base64


class BrowserController:
    def __init__(self):
        self.pw = sync_playwright().start()
        # Headless Chromium — no display needed
        self.browser = self.pw.chromium.launch(headless=True)
        self.page = self.browser.new_page()

    def navigate(self, url: str):
        """Navigate to URL and wait for page load"""
        self.page.goto(url)
        self.page.wait_for_load_state("networkidle")

    def get_text(self) -> str:
        """Get all visible text — fast, no screenshot needed"""
        return self.page.inner_text("body")

    def get_html(self) -> str:
        """Get full HTML content"""
        return self.page.content()

    def screenshot(self) -> str:
        """Returns base64 screenshot — use when AI needs to SEE the page"""
        img_bytes = self.page.screenshot()
        return base64.b64encode(img_bytes).decode()

    def click_by_text(self, text: str):
        """Click element by visible text — no coordinates needed"""
        self.page.click(f"text={text}")

    def click_by_selector(self, selector: str):
        """Click element by CSS selector"""
        self.page.click(selector)

    def fill_input(self, selector: str, value: str):
        """Fill input field"""
        self.page.fill(selector, value)

    def run_js(self, js_code: str):
        """Execute arbitrary JavaScript in the page context"""
        return self.page.evaluate(js_code)

    def wait_for_element(self, selector: str, timeout=10000):
        """Wait for element to appear"""
        self.page.wait_for_selector(selector, timeout=timeout)

    def get_all_links(self) -> list:
        """Get all links on the page"""
        return self.page.evaluate("""
            () => Array.from(document.querySelectorAll('a'))
                .map(a => ({ text: a.innerText, href: a.href }))
        """)

    def close(self):
        """Close browser"""
        self.browser.close()
        self.pw.stop()
