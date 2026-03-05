import asyncio
import logging
import os
import sys

# Add current directory to path for imports
sys.path.insert(0, os.getcwd())

from execution.bash_executor import BashExecutor
from execution.uia_executor import UIAExecutor
from execution.com_executor import COMExecutor

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

async def test_bash_control():
    print("\n--- Testing BASH/SHELL Control ---")
    executor = BashExecutor()
    # Test a simple system command
    result = await executor.execute("echo 'Control Layer: Bash OK'")
    print(f"Bash Output: {result['output'].strip()}")
    
    # Test getting process list
    result = await executor.execute("tasklist | findstr /i \"python\"")
    print(f"Bash Process Check (Partial): {result['output'].splitlines()[0] if result['output'] else 'No python processes found'}")
    return result["success"]

async def test_uia_control():
    print("\n--- Testing UIA (UI Automation) Control ---")
    executor = UIAExecutor()
    # Test listing windows (No model involved, just raw UIA access)
    test_code = """
import pywinauto
desktop = pywinauto.Desktop(backend="uia")
windows = [w.window_text() for w in desktop.windows() if w.is_visible()]
print(f"Found {len(windows)} visible windows.")
output = f"Visible windows: {windows[:3]}..."
"""
    result = await executor.execute(test_code)
    print(f"UIA Output: {result.get('output', 'Success')}")
    return result["success"]

async def test_com_control():
    print("\n--- Testing COM (Office/System) Control ---")
    executor = COMExecutor()
    # Test COM initialization and a safe check
    # We'll try to check if Word is running without starting it
    test_code = """
import win32com.client
import pythoncom
try:
    # Try to get existing instance
    word = win32com.client.GetActiveObject("Word.Application")
    print("Word is currently running.")
except Exception:
    print("Word is not running, but COM layer initialized successfully.")
"""
    result = await executor.execute(test_code)
    print(f"COM Output: {result.get('output', 'Success')}")
    return result["success"]

async def main():
    print("========================================")
    print("     AI-OS CONTROL LAYER VALIDATION     ")
    print("========================================")
    
    bash_ok = await test_bash_control()
    uia_ok = await test_uia_control()
    com_ok = await test_com_control()
    
    print("\n========================================")
    print("             SUMMARY RESULT             ")
    print("========================================")
    print(f"BASH CONTROL: {'✅ PASSED' if bash_ok else '❌ FAILED'}")
    print(f"UIA CONTROL:  {'✅ PASSED' if uia_ok else '❌ FAILED'}")
    print(f"COM CONTROL:  {'✅ PASSED' if com_ok else '❌ FAILED'}")
    print("========================================")
    
    if bash_ok and uia_ok and com_ok:
        print("\nSUCCESS: The AI now has direct hardware/OS-level control capabilities.")
    else:
        print("\nWARNING: Some control components failed to initialize.")

if __name__ == "__main__":
    asyncio.run(main())
