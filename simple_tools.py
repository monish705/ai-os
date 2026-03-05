import subprocess
import pyautogui
import mss
import pytesseract
import time
from PIL import Image

# Configure pyautogui safety
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

def run_shell(cmd):
    """Executes a shell command and returns output."""
    try:
        result = subprocess.run(
            cmd, shell=True,
            capture_output=True, text=True
        )
        return result.stdout + result.stderr
    except Exception as e:
        return str(e)

def screenshot():
    """Takes a screenshot and returns the file path."""
    with mss.mss() as sct:
        # Get the first monitor (primary)
        monitor = sct.monitors[1]
        output = "screen.png"
        sct.shot(mon=1, output=output)
        return output

def click(x, y):
    """Clicks at the specified coordinates."""
    pyautogui.click(x, y)

def move(x, y):
    """Moves the mouse to the specified coordinates."""
    pyautogui.moveTo(x, y)

def type_text(text):
    """Types text with a small delay."""
    pyautogui.write(text, interval=0.02)

def press(key):
    """Presses a single key."""
    pyautogui.press(key)

def hotkey(*keys):
    """Presses a combination of keys."""
    pyautogui.hotkey(*keys)

def ocr(path):
    """Performs OCR on the image at the given path."""
    try:
        return pytesseract.image_to_string(Image.open(path))
    except Exception as e:
        return f"OCR Error: {e}. Is Tesseract installed and in PATH?"
