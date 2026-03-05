"""
AI-OS Local Client v4 (Windows) - Full Power Edition

This client can execute ANY command type:
- GUI (pyautogui)
- Terminal (subprocess)
- Python (stdlib)
- File operations

Receives structured JSON with thinking/confidence for debugging.
"""

import time
import base64
import requests
import pyautogui
import subprocess
import os
import sys
import shutil
import glob
from io import BytesIO
from datetime import datetime

# -------------------------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------------------------
API_URL = "http://localhost:8000"

MAX_STEPS = 50
STEP_DELAY = 1.5
ERROR_LIMIT = 3

TASK_INSTRUCTION = """
Perform my End-of-Day System Wrap-up.

1. System Hygiene:
   - Scan my 'Downloads' folder (C:\\Users\\brind\\Downloads).
   - Create subfolders named '_Installers' and '_Archives'.
   - Move .exe/.msi to _Installers and .zip/.rar to _Archives.

2. Health Check:
   - Check running processes (Task Manager or 'tasklist').
   - Note if Chrome/Firefox memory usage is excessive.
   - Check free disk space on C: drive.

3. Intel Briefing:
   - Search web for 'Trending AI Agent GitHub repositories this week'.
   - Pick top 2 and summarize.

4. Deliverable:
   - Create 'EOD_Report_[Date].md' on Desktop with cleanup stats, health check, and research summary.
"""

# -------------------------------------------------------------------------
# EXECUTION ENGINE - Full Power
# -------------------------------------------------------------------------

def execute_command(command: str, command_type: str) -> tuple:
    """
    Execute ANY command type. Returns (success, result_message).
    
    Command types:
    - gui: pyautogui commands
    - terminal: subprocess commands
    - python: any Python code
    - file: file operations
    - browser: playwright-based browser actions
    - web_search: DuckDuckGo API search
    """
    
    # Try to import specialized tools
    browser = None
    web_search = None
    try:
        from tools.browser_manager import get_browser
        browser = get_browser(headless=True)
        from tools.web_search import WebSearch
        web_search = WebSearch
    except ImportError:
        pass

    # Create safe execution namespace
    exec_globals = {
        "pyautogui": pyautogui,
        "subprocess": subprocess,
        "os": os,
        "shutil": shutil,
        "glob": glob,
        "time": time,
        "datetime": datetime,
        "browser": browser,
        "web_search": web_search,
        "__builtins__": __builtins__,
    }
    exec_locals = {}
    
    try:
        if command == "pass":
            return True, "No action needed"
        
        # Execute the command
        exec(command, exec_globals, exec_locals)
        
        # Check for captured output
        result = exec_locals.get("result", exec_locals.get("output", "Executed successfully"))
        return True, str(result)[:200]
        
    except pyautogui.FailSafeException:
        raise  # Propagate failsafe
    except Exception as e:
        return False, f"Error: {str(e)[:100]}"


def capture_screen_b64():
    """Capture screen and convert to Base64"""
    screenshot = pyautogui.screenshot()
    buffered = BytesIO()
    screenshot.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()


def send_feedback(subtask_id: str, success: bool, result: str = ""):
    """Send execution feedback to server"""
    try:
        requests.post(
            f"{API_URL}/feedback",
            params={"subtask_id": subtask_id, "success": success, "message": result},
            timeout=5
        )
    except:
        pass


def display_progress(plan_progress: dict):
    """Display progress bar"""
    if not plan_progress:
        return
    total = plan_progress.get("total", 0)
    completed = plan_progress.get("completed", 0)
    if total == 0:
        return
    pct = (completed / total) * 100
    bar_width = 30
    filled = int(bar_width * completed / total)
    bar = "█" * filled + "░" * (bar_width - filled)
    print(f"   📊 [{bar}] {completed}/{total} ({pct:.0f}%)")

# -------------------------------------------------------------------------
# MAIN LOOP
# -------------------------------------------------------------------------

def run():
    print("=" * 60)
    print("  AI-OS LOCAL CLIENT v4")
    print("  FULL POWER MODE")
    print("=" * 60)
    print(f"\n🔗 Server: {API_URL}")
    print(f"📏 Screen: {pyautogui.size()}")
    print("⚠️  SAFETY: Mouse to CORNER to abort!")
    print("\nCapabilities:")
    print("  ✓ GUI Control (pyautogui)")
    print("  ✓ Terminal (subprocess)")
    print("  ✓ File Operations (Python)")
    print("  ✓ Structured Actions")
    print("\nStarting in 3s...")
    time.sleep(3)

    # Initialize
    try:
        print("\n🔄 Initializing...")
        resp = requests.post(f"{API_URL}/reset", json={"instruction": TASK_INSTRUCTION}, timeout=30)
        init = resp.json()
        print(f"✅ Initialized: {init.get('subtask_count', 0)} subtasks")
        if init.get("memory_available"):
            print("   ✓ Memory system connected")
    except Exception as e:
        print(f"❌ Init failed: {e}")
        return

    # Main loop
    step = 0
    errors = 0
    
    while step < MAX_STEPS:
        step += 1
        print(f"\n{'─'*50}")
        print(f"📍 STEP {step}/{MAX_STEPS}")
        
        # Capture
        try:
            screen = capture_screen_b64()
        except Exception as e:
            print(f"   ❌ Screenshot error: {e}")
            errors += 1
            if errors >= ERROR_LIMIT:
                break
            continue
        
        # Get action
        print("   🧠 Analyzing...")
        try:
            resp = requests.post(
                f"{API_URL}/step",
                json={"instruction": TASK_INSTRUCTION, "screenshot_base64": screen, "step_count": step},
                timeout=60
            )
            data = resp.json()
        except Exception as e:
            print(f"   ❌ API error: {e}")
            errors += 1
            if errors >= ERROR_LIMIT:
                break
            continue
        
        errors = 0
        
        # Parse structured response
        thinking = data.get("thinking", "")
        command = data.get("command", "")
        command_type = data.get("command_type", "python")
        expected = data.get("expected_result", "")
        confidence = data.get("confidence", 0.5)
        subtask = data.get("subtask", "")
        subtask_id = data.get("subtask_id", "")
        done = data.get("done", False)
        
        # Display
        if thinking:
            print(f"   💭 Thinking: {thinking[:60]}...")
        print(f"   🎮 Command ({command_type}): {command[:50]}...")
        print(f"   📊 Confidence: {confidence:.2f}")
        if expected:
            print(f"   🎯 Expected: {expected[:40]}...")
        
        # Check done
        if done:
            print("\n🎉 TASK COMPLETE!")
            break
        
        # Stuck detection
        if confidence < 0.4:
            print("   ⚠️ Low confidence - may be stuck")
        
        # Execute
        if command and command != "pass":
            success, result = execute_command(command, command_type)
            
            if success:
                print(f"   ✅ Success: {result[:40]}...")
            else:
                print(f"   ❌ Failed: {result}")
            
            # Send feedback (BIDIRECTIONAL)
            if subtask_id:
                send_feedback(subtask_id, success, result)
        
        # Progress
        try:
            status = requests.get(f"{API_URL}/status", timeout=5).json()
            display_progress(status.get("plan_progress"))
        except:
            pass
        
        time.sleep(STEP_DELAY)
    
    # Summary
    print("\n" + "=" * 60)
    print("  SESSION COMPLETE")
    print("=" * 60)
    print(f"  Steps: {step}")
    print(f"  Time: {datetime.now().strftime('%H:%M:%S')}")


if __name__ == "__main__":
    try:
        run()
    except pyautogui.FailSafeException:
        print("\n🛑 EMERGENCY STOP")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 Stopped")
        sys.exit(0)
