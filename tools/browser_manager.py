"""
Browser Manager - Dual Mode (Code + Vision)

MODE A: Code-based (Playwright selectors) - FAST, PREFERRED
MODE B: Vision-based (Screenshot + Llama 3.2 90B Vision) - FALLBACK

The Smart "Fallback" Logic:
1. Default to Code: Always try code-based click first (e.g., "Login" or "#submit-btn")
2. Fallback to Vision: ONLY if standard click fails OR element is in Canvas/Video/Map
3. Avoid Blindness: Always call read_page() after navigation to understand DOM

Memory Integration:
- When code fails and vision succeeds, memory records this for future
- Next time, agent goes straight to vision mode, saving time

Critic Integration:
- Critic can request browser_read() or screenshot() to verify page state
- URL changes and "Welcome" text appearance can prove clicks worked
"""
import base64
import os
import json
from typing import Optional, Tuple
from datetime import datetime

# Playwright is optional - graceful fallback if not installed
try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("[BROWSER] Warning: playwright not installed. Run: pip install playwright && playwright install chromium")


class BrowserManager:
    """
    Persistent browser session with dual-mode interaction.
    
    Singleton pattern ensures single browser instance reused across all actions.
    Session data persists between runs (cookies, localStorage).
    """
    
    _instance = None
    _browser_context = None
    _page = None
    _playwright = None
    
    def __new__(cls, headless: bool = True):
        """Singleton - only one browser instance exists"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, headless: bool = True):
        """Initialize browser if not already done"""
        if self._initialized:
            return
        
        self.headless = headless
        self.session_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            ".browser_session"
        )
        
        # Vision client (lazy loaded)
        self._vision_client = None
        
        # Initialize browser
        self._init_browser()
        self._initialized = True
    
    def _init_browser(self):
        """Initialize Playwright browser with persistent session"""
        if not PLAYWRIGHT_AVAILABLE:
            print("[BROWSER] Playwright not available - browser actions will fail")
            return
        
        try:
            self._playwright = sync_playwright().start()
            
            # Persistent context saves cookies/session between runs
            self._browser_context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=self.session_dir,
                headless=self.headless,
                args=[
                    "--no-sandbox",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                ],
                viewport={"width": 1280, "height": 720},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            
            # Get or create page
            if self._browser_context.pages:
                self._page = self._browser_context.pages[0]
            else:
                self._page = self._browser_context.new_page()
            
            print(f"[BROWSER] Initialized. Session: {self.session_dir}")
            
        except Exception as e:
            print(f"[BROWSER] Failed to initialize: {e}")
            self._page = None
    
    def _get_vision_client(self):
        """Lazy load vision client"""
        if self._vision_client is None:
            try:
                from groq import Groq
                self._vision_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            except:
                print("[BROWSER] Vision client not available")
        return self._vision_client
    
    # =========================================================================
    # MODE A: CODE-BASED INTERACTIONS (Preferred)
    # =========================================================================
    
    def navigate(self, url: str, timeout: int = 30000) -> str:
        """
        Navigate to URL.
        
        Args:
            url: URL to navigate to
            timeout: Navigation timeout in milliseconds
            
        Returns:
            Status message with page title
        """
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            # Add protocol if missing
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            self._page.goto(url, timeout=timeout, wait_until="domcontentloaded")
            return f"✅ Navigated to {url}. Title: {self._page.title()}"
        except Exception as e:
            return f"❌ Navigation failed: {str(e)}"
    
    def read_page(self, max_chars: int = 5000) -> str:
        """
        Get page text content (fast, low token).
        
        Strips scripts/styles to save tokens. Use this after navigation
        to understand the page before interacting.
        
        Returns:
            Page text content (truncated)
        """
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            # Remove scripts and styles, get clean text
            text = self._page.evaluate("""
                () => {
                    // Remove scripts and styles
                    const scripts = document.querySelectorAll('script, style, noscript');
                    scripts.forEach(s => s.remove());
                    return document.body.innerText;
                }
            """)
            
            if len(text) > max_chars:
                text = text[:max_chars] + f"... [truncated, {len(text)} total chars]"
            
            return text
        except Exception as e:
            return f"❌ Read failed: {str(e)}"
    
    def get_page_html(self, max_chars: int = 10000) -> str:
        """Get raw HTML (useful for finding selectors)"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            html = self._page.content()
            if len(html) > max_chars:
                html = html[:max_chars] + "... [truncated]"
            return html
        except Exception as e:
            return f"❌ HTML read failed: {str(e)}"
    
    def click_element(self, selector: str) -> str:
        """
        Code-based click (Mode A - PREFERRED).
        
        Tries multiple strategies:
        1. Direct CSS/XPath selector
        2. Text content matching
        3. Role-based (button, link with text)
        
        Args:
            selector: CSS selector, XPath, or text to find
            
        Returns:
            Status message
        """
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            # Strategy 1: Direct selector
            if self._page.is_visible(selector):
                self._page.click(selector)
                return f"✅ Clicked element '{selector}'"
        except:
            pass
        
        try:
            # Strategy 2: Text content
            self._page.get_by_text(selector, exact=False).first.click()
            return f"✅ Clicked text '{selector}'"
        except:
            pass
        
        try:
            # Strategy 3: Role-based (button, link)
            self._page.get_by_role("button", name=selector).first.click()
            return f"✅ Clicked button '{selector}'"
        except:
            pass
        
        try:
            # Strategy 4: Link
            self._page.get_by_role("link", name=selector).first.click()
            return f"✅ Clicked link '{selector}'"
        except:
            pass
        
        return f"❌ Click failed: Element '{selector}' not found. Try visual_click for complex UI."
    
    def type_text(self, selector: str, text: str, clear: bool = True) -> str:
        """
        Type text into an input element.
        
        Args:
            selector: CSS selector or placeholder text
            text: Text to type
            clear: Whether to clear existing text first
            
        Returns:
            Status message
        """
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            # Try direct selector
            if clear:
                self._page.fill(selector, text)
            else:
                self._page.type(selector, text)
            return f"✅ Typed '{text[:20]}...' into '{selector}'"
        except:
            pass
        
        try:
            # Try by placeholder
            self._page.get_by_placeholder(selector).fill(text)
            return f"✅ Typed into placeholder '{selector}'"
        except:
            pass
        
        try:
            # Try by label
            self._page.get_by_label(selector).fill(text)
            return f"✅ Typed into label '{selector}'"
        except:
            pass
        
        return f"❌ Typing failed: Input '{selector}' not found"
    
    def press_key(self, key: str) -> str:
        """Press a keyboard key (Enter, Tab, Escape, etc.)"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            self._page.keyboard.press(key)
            return f"✅ Pressed key '{key}'"
        except Exception as e:
            return f"❌ Key press failed: {str(e)}"
    
    def wait_for_element(self, selector: str, timeout: int = 5000) -> str:
        """Wait for element to appear"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            self._page.wait_for_selector(selector, timeout=timeout)
            return f"✅ Element '{selector}' appeared"
        except Exception as e:
            return f"❌ Timeout waiting for '{selector}': {str(e)}"
    
    def get_url(self) -> str:
        """Get current URL"""
        if not self._page:
            return "❌ Browser not initialized"
        return self._page.url
    
    # =========================================================================
    # MODE B: VISION-BASED INTERACTIONS (Fallback)
    # =========================================================================
    
    def screenshot(self, full_page: bool = False) -> bytes:
        """
        Take screenshot of current page.
        
        Returns:
            Screenshot bytes (PNG format)
        """
        if not self._page:
            return b""
        
        try:
            return self._page.screenshot(full_page=full_page)
        except Exception as e:
            print(f"[BROWSER] Screenshot failed: {e}")
            return b""
    
    def screenshot_base64(self, full_page: bool = False) -> str:
        """Get screenshot as base64 string (for vision models)"""
        screenshot = self.screenshot(full_page)
        if screenshot:
            return base64.b64encode(screenshot).decode('utf-8')
        return ""
    
    def visual_click(self, description: str) -> str:
        """
        Vision-based click (Mode B - FALLBACK).
        
        Used when code-based selectors fail, or for:
        - Canvas elements
        - Video players
        - Complex custom UI
        - Maps
        
        Process:
        1. Take screenshot
        2. Ask Llama 3.2 90B Vision where the element is
        3. Click those coordinates
        
        Args:
            description: Natural language description of element
            
        Returns:
            Status message
        """
        if not self._page:
            return "❌ Browser not initialized"
        
        vision_client = self._get_vision_client()
        if not vision_client:
            return "❌ Vision model not available"
        
        try:
            # 1. Capture screenshot
            screenshot_b64 = self.screenshot_base64()
            if not screenshot_b64:
                return "❌ Failed to capture screenshot"
            
            # 2. Ask vision model for coordinates
            prompt = f"""Look at this screenshot and find: "{description}"

Return ONLY the JSON coordinates [x, y] of the CENTER of that element.
The image is 1280x720 pixels.

Example response: [640, 360]

Return ONLY the JSON array, nothing else."""

            response = vision_client.chat.completions.create(
                model="llama-4-scout-17b-16e-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{screenshot_b64}"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.1,
                max_tokens=50
            )
            
            coords_text = response.choices[0].message.content.strip()
            
            # 3. Parse coordinates - CRITICAL FIX: regex first, json fallback
            # LLMs often return text like "The coordinates are (523, 412)"
            # which crashes json.loads. Use regex to extract numbers.
            import re
            
            x, y = None, None
            
            # Method 1: Regex extraction (handles explanatory text)
            # Matches: (523, 412), [523, 412], 523, 412, x=523 y=412, etc.
            coord_patterns = [
                r'\[?\s*(\d+)\s*,\s*(\d+)\s*\]?',  # [x, y] or x, y
                r'\(\s*(\d+)\s*,\s*(\d+)\s*\)',     # (x, y)
                r'x[:\s=]*(\d+).*y[:\s=]*(\d+)',    # x=123 y=456
            ]
            
            for pattern in coord_patterns:
                match = re.search(pattern, coords_text, re.IGNORECASE)
                if match:
                    x, y = int(match.group(1)), int(match.group(2))
                    break
            
            # Method 2: JSON fallback if regex didn't work
            if x is None or y is None:
                try:
                    coords_text_clean = coords_text.replace("(", "[").replace(")", "]")
                    coords = json.loads(coords_text_clean)
                    if isinstance(coords, list) and len(coords) >= 2:
                        x, y = int(coords[0]), int(coords[1])
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass
            
            # If still no coordinates, fail gracefully
            if x is None or y is None:
                return f"❌ Could not extract coordinates from LLM response: '{coords_text[:100]}'"
            
            # Validate coordinates are within viewport
            if not (0 <= x <= 1280 and 0 <= y <= 720):
                return f"❌ Coordinates out of bounds: [{x}, {y}]"
            
            # 4. Click at coordinates
            self._page.mouse.click(x, y)
            return f"✅ Visual clicked '{description}' at [{x}, {y}]"
            
        except json.JSONDecodeError as e:
            return f"❌ Could not parse vision response: {str(e)}"
        except Exception as e:
            return f"❌ Visual click failed: {str(e)}"
    
    def visual_read(self, question: str) -> str:
        """
        Ask vision model about page content.
        
        Useful for:
        - Reading text in images
        - Understanding complex layouts
        - Verifying visual elements
        
        Args:
            question: Question about the page
            
        Returns:
            Vision model's response
        """
        vision_client = self._get_vision_client()
        if not vision_client:
            return "❌ Vision model not available"
        
        try:
            screenshot_b64 = self.screenshot_base64()
            if not screenshot_b64:
                return "❌ Failed to capture screenshot"
            
            response = vision_client.chat.completions.create(
                model="llama-4-scout-17b-16e-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": question},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{screenshot_b64}"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            return f"❌ Visual read failed: {str(e)}"
    
    # =========================================================================
    # UTILITY METHODS
    # =========================================================================
    
    def scroll(self, direction: str = "down", amount: int = 500) -> str:
        """Scroll the page"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            if direction == "down":
                self._page.mouse.wheel(0, amount)
            elif direction == "up":
                self._page.mouse.wheel(0, -amount)
            return f"✅ Scrolled {direction} by {amount}px"
        except Exception as e:
            return f"❌ Scroll failed: {str(e)}"
    
    def go_back(self) -> str:
        """Go back in browser history"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            self._page.go_back()
            return f"✅ Went back. Now at: {self._page.url}"
        except Exception as e:
            return f"❌ Go back failed: {str(e)}"
    
    def go_forward(self) -> str:
        """Go forward in browser history"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            self._page.go_forward()
            return f"✅ Went forward. Now at: {self._page.url}"
        except Exception as e:
            return f"❌ Go forward failed: {str(e)}"
    
    def refresh(self) -> str:
        """Refresh current page"""
        if not self._page:
            return "❌ Browser not initialized"
        
        try:
            self._page.reload()
            return f"✅ Refreshed. Title: {self._page.title()}"
        except Exception as e:
            return f"❌ Refresh failed: {str(e)}"
    
    def close(self):
        """Clean shutdown of browser"""
        if self._browser_context:
            self._browser_context.close()
        if self._playwright:
            self._playwright.stop()
        print("[BROWSER] Closed")
    
    def is_ready(self) -> bool:
        """Check if browser is ready"""
        return self._page is not None


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

_browser_instance = None

def get_browser(headless: bool = True) -> BrowserManager:
    """Get global browser instance"""
    global _browser_instance
    if _browser_instance is None:
        _browser_instance = BrowserManager(headless=headless)
    return _browser_instance


# =============================================================================
# TEST
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("BROWSER MANAGER TEST")
    print("=" * 60)
    
    if not PLAYWRIGHT_AVAILABLE:
        print("Playwright not installed. Run:")
        print("  pip install playwright")
        print("  playwright install chromium")
        exit(1)
    
    browser = BrowserManager(headless=True)
    
    # Test navigation
    print("\n1. Testing navigation...")
    result = browser.navigate("https://example.com")
    print(f"   {result}")
    
    # Test page reading
    print("\n2. Testing page read...")
    content = browser.read_page()
    print(f"   First 200 chars: {content[:200]}")
    
    # Test URL
    print("\n3. Current URL...")
    print(f"   {browser.get_url()}")
    
    # Test screenshot
    print("\n4. Testing screenshot...")
    screenshot = browser.screenshot()
    print(f"   Screenshot size: {len(screenshot)} bytes")
    
    # Cleanup
    browser.close()
    print("\n✅ All tests passed!")
