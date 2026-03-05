from playwright.sync_api import sync_playwright

def browse(url, actions):
    """
    Opens a URL and performs a list of actions.
    actions: list of dicts with keys "type", "selector", "text", "ms"
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(url)

        for act in actions:
            if act["type"] == "click":
                page.click(act["selector"])
            elif act["type"] == "type":
                page.fill(act["selector"], act["text"])
            elif act["type"] == "wait":
                page.wait_for_timeout(act["ms"])

        # Return page content for state
        return page.content()
