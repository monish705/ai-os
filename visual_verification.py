import asyncio
import subprocess
import time
import os
import sys

# Add current directory to path for imports
sys.path.insert(0, os.getcwd())

from execution.bash_executor import BashExecutor
from execution.uia_executor import UIAExecutor

async def run_visual_test():
    print("=== STARTING VISUAL CONTROL TEST ===")
    print("Goal: Open Notepad and type a message to verify direct control.")
    
    bash = BashExecutor()
    uia = UIAExecutor()
    
    # 1. Open Notepad using Bash
    print("\n1. Opening Notepad via Bash...")
    await bash.execute("start notepad.exe")
    time.sleep(2) # Wait for it to open
    
    # 2. Type message using UIA
    print("2. Locating Notepad and typing message via UIA...")
    type_code = """
import pywinauto
from pywinauto import Desktop
import time

try:
    # Connect to the Notepad window
    desktop = Desktop(backend="uia")
    notepad = desktop.window(title_re=".*Notepad.*")
    
    if notepad.exists():
        notepad.set_focus()
        # Find the document/edit area and type
        # Different versions of Notepad have different structures
        # We'll try common selectors
        try:
            edit = notepad.child_window(control_type="Document")
        except:
            edit = notepad.child_window(class_name="Edit")
            
        edit.type_keys("AI-OS CONTROL LAYER VERIFIED!{ENTER}The system has direct hardware access.{ENTER}Time: " + time.ctime(), with_spaces=True)
        print("Successfully typed into Notepad.")
    else:
        print("Could not find Notepad window.")
except Exception as e:
    print(f"Error during typing: {e}")
"""
    result = await uia.execute(type_code)
    print(f"UIA Typing Result: {result.get('output', 'Success')}")
    
    print("\n=== VISUAL TEST COMPLETE ===")
    print("Check your screen for an open Notepad window with the message.")

if __name__ == "__main__":
    asyncio.run(run_visual_test())
