import pyautogui
import keyboard
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class KeyboardExecutor:
    async def execute(self, code: str) -> Dict[str, Any]:
        """
        Execute keyboard/hotkey operations.
        Example code: 'pyautogui.hotkey("ctrl", "shift", "esc")' or 'keyboard.write("Typed via keyboard lib")'
        """
        import sys
        from io import StringIO
        
        output_buffer = StringIO()
        old_stdout = sys.stdout
        sys.stdout = output_buffer
        
        namespace = {
            "pyautogui": pyautogui,
            "keyboard": keyboard,
            "__builtins__": __builtins__
        }
        try:
            exec(code, namespace)
            sys.stdout = old_stdout
            captured = output_buffer.getvalue()
            return {
                "success": True, 
                "output": f"Keyboard operation successful. Output: {captured}" if captured else "Keyboard operation successful", 
                "error": None
            }
        except Exception as e:
            sys.stdout = old_stdout
            logger.error(f"Keyboard Execution Error: {e}")
            return {"success": False, "output": output_buffer.getvalue(), "error": str(e)}
