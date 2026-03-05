import asyncio
import os
import sys
import json
import base64
from datetime import datetime

# Add current directory to path
sys.path.insert(0, os.getcwd())

from execution.action_router import ActionRouter
from models.action_schema import (
    Action, ActionType, FileWriteParams, FileReadParams, 
    WebSearchParams, BrowserNavigateParams, ScreenshotParams
)

async def test_all_tools():
    print("========================================")
    print("     OS-WIDE TOOL SUITE VALIDATION     ")
    print("========================================")
    
    router = ActionRouter(enable_policy=False, enable_critic=False)
    
    # 1. FILE OPERATIONS
    print("\n1. Testing File System Tools...")
    test_file = os.path.join(os.getcwd(), "tool_test.txt")
    write_res = router._exec_file_write(FileWriteParams(path=test_file, content="Tool Test Content " + str(datetime.now())))
    print(f"   Write Status: {write_res['status']}")
    
    read_res = router._exec_file_read(FileReadParams(path=test_file))
    print(f"   Read Output: {read_res.get('output', 'Error')}")
    
    # 2. WEB SEARCH (API-based, no model)
    print("\n2. Testing Web Search API...")
    search_res = router._exec_web_search(WebSearchParams(query="How to use win32com python", max_results=3))
    print(f"   Search Status: {search_res['status']}")
    if search_res['status'] == "success":
        print(f"   Summary Snippet: {search_res['output'][:100]}...")
    
    # 3. BROWSER (Headless Playwright)
    print("\n3. Testing Browser Engine (Headless)...")
    try:
        # Wrap sync browser calls to avoid 'Sync API inside asyncio loop' error
        def browser_test():
            return router._exec_browser_navigate(BrowserNavigateParams(url="https://www.google.com", timeout=15000))
        
        nav_res = await asyncio.to_thread(browser_test)
        print(f"   Navigate Status: {nav_res['status']}")
        if nav_res['status'] != "success":
            print(f"   Browser Error: {nav_res.get('error')}")
    except Exception as e:
        print(f"   Browser Error: {e}")

    # 4. SCREENSHOT (Vision hardware check)
    print("\n4. Testing Screenshot Capture (Hardware Layer)...")
    # This tests the screenshot part of vision without needing a reasoning model
    snap_res = router._exec_screenshot(ScreenshotParams(compress=True))
    print(f"   Capture Status: {snap_res['status']}")
    if snap_res['status'] == "success":
        # Save a sample to disk for visual proof
        with open("capture_proof.png", "wb") as f:
            f.write(base64.b64decode(snap_res["screenshot_base64"]))
        print(f"   Proof saved: capture_proof.png")

    # 5. SCENE CLASSIFIER (Heuristic layer)
    print("\n5. Testing Scene Classifier Heuristics...")
    if hasattr(router, 'classifier') and router.classifier:
        scene = router.classifier.classify()
        print(f"   Detected Scene Type: {scene.value}")

    print("\n========================================")
    print("           VALIDATION COMPLETE          ")
    print("========================================")

if __name__ == "__main__":
    asyncio.run(test_all_tools())
