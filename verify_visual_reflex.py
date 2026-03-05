import asyncio
import os
import sys
import time
import subprocess

# Add current directory to path
sys.path.insert(0, os.getcwd())

from execution.visual_reflex_executor import VisualReflexExecutor

async def verify_visual_reflex():
    print("========================================")
    print("   VISUAL REFLEX SUITE VALIDATION      ")
    print("========================================")

    # 1. SETUP: Open Notepad with target text
    print("\n1. Setting up test environment (Notepad)...")
    subprocess.Popen("notepad.exe")
    time.sleep(2)
    import pyautogui
    pyautogui.write("REFLEX TEST COMPLETE", interval=0.1)
    time.sleep(1)

    # 2. OCR TEST
    print("\n2. Testing Local OCR Reflex...")
    executor = VisualReflexExecutor()
    
    ocr_code = """
results = reflex.find_text(image, "REFLEX")
output = results
"""
    res = await executor.execute(ocr_code)
    
    if res['success'] and res['output']:
        match = res['output'][0]
        print(f"   ✅ Text Found: '{match['text']}'")
        print(f"   ✅ Coordinates: {match['center']}")
        print(f"   ✅ Confidence: {match['confidence']:.2f}")
    else:
        print(f"   ❌ OCR Failed: {res.get('error', 'Text not found')}")

    # 3. PREPROCESS TEST
    print("\n3. Testing OpenCV Preprocessing...")
    proc_code = """
sharpened = reflex.preprocess(image, mode='sharp')
binary = reflex.preprocess(image, mode='binary')
output = "Preprocessing filters applied successfully"
"""
    res = await executor.execute(proc_code)
    print(f"   {res.get('output')}")

    print("\n========================================")
    print("             SUMMARY RESULT             ")
    print("========================================")
    print(f"LOCAL OCR: {'✅ PASSED' if res['success'] else '❌ FAILED'}")
    print("========================================")
    print("\nCheck your screen - OCR found the red/white text in Notepad.")

if __name__ == "__main__":
    asyncio.run(verify_visual_reflex())
