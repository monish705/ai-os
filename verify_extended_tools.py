import asyncio
import os
import sys

# Add current directory to path
sys.path.insert(0, os.getcwd())

from execution.window_executor import WindowExecutor
from execution.clipboard_executor import ClipboardExecutor
from execution.process_executor import ProcessExecutor
from execution.keyboard_executor import KeyboardExecutor

async def verify_extended_tools():
    print("========================================")
    print("   EXTENDED CONTROL SUITE VALIDATION    ")
    print("========================================")

    # 1. CLIPBOARD TEST
    print("\n1. Testing Clipboard Tool...")
    clip_exec = ClipboardExecutor()
    test_text = "AI-OS Advanced Control Layer"
    await clip_exec.execute(f"pyperclip.copy('{test_text}')")
    res = await clip_exec.execute("output = pyperclip.paste()")
    print(f"   Clipboard Output: {res['output']}")
    clip_ok = res['output'] == test_text

    # 2. PROCESS TEST
    print("\n2. Testing Process Manager...")
    proc_exec = ProcessExecutor()
    res = await proc_exec.execute("output = [p.name() for p in psutil.process_iter()][:5]")
    print(f"   Sample Processes: {res['output']}")
    proc_ok = len(res['output']) > 0

    # 3. WINDOW TEST
    print("\n3. Testing Window Manager...")
    win_exec = WindowExecutor()
    # Try to find the active window (likely the terminal)
    res = await win_exec.execute("output = gw.getActiveWindow().title")
    print(f"   Active Window: {res.get('output', 'Success')}")
    win_ok = res['success']

    # 4. KEYBOARD TEST
    print("\n4. Testing Keyboard Tool (Non-destructive)...")
    kb_exec = KeyboardExecutor()
    # Press shift to see if it works without side effects
    res = await kb_exec.execute("pyautogui.press('shift')")
    print(f"   Keyboard Result: {res['success']}")
    kb_ok = res['success']

    print("\n========================================")
    print("             SUMMARY RESULT             ")
    print("========================================")
    print(f"CLIPBOARD: {'✅ PASSED' if clip_ok else '❌ FAILED'}")
    print(f"PROCESS:   {'✅ PASSED' if proc_ok else '❌ FAILED'}")
    print(f"WINDOW:    {'✅ PASSED' if win_ok else '❌ FAILED'}")
    print(f"KEYBOARD:  {'✅ PASSED' if kb_ok else '❌ FAILED'}")
    print("========================================")

if __name__ == "__main__":
    asyncio.run(verify_extended_tools())
