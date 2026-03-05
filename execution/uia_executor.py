import os
import logging
from pywinauto import Application, Desktop

logger = logging.getLogger(__name__)

class UIAExecutor:
    def __init__(self):
        self.namespace = {
            "pywinauto": None, # Will be imported in execute first run if needed, or we can pre-import
            "Application": None,
            "Desktop": None,
            "os": None,
            "__builtins__": __builtins__
        }
        # Pre-populate common modules
        import pywinauto
        from pywinauto import Application, Desktop
        import os
        import pyautogui
        self.namespace.update({
            "pywinauto": pywinauto,
            "Application": Application,
            "Desktop": Desktop,
            "os": os,
            "pyautogui": pyautogui
        })

    async def execute(self, code: str):
        """
        Execute python code that uses pywinauto with PERSISTENT STATE.
        Returns a StructuredResult with verification evidence.
        """
        import sys
        import base64
        import pyautogui
        from io import StringIO, BytesIO
        from models.action_schema import StructuredResult, ErrorDetails
        
        output_buffer = StringIO()
        old_stdout = sys.stdout
        sys.stdout = output_buffer
        
        # Capture BEFORE screenshot
        try:
            buffered_before = BytesIO()
            pyautogui.screenshot().save(buffered_before, format="PNG")
            img_before_b64 = base64.b64encode(buffered_before.getvalue()).decode()
        except Exception:
            img_before_b64 = None
        
        try:
            exec(code, self.namespace)
            sys.stdout = old_stdout
            captured = output_buffer.getvalue()
            
            # Capture AFTER screenshot
            try:
                buffered_after = BytesIO()
                pyautogui.screenshot().save(buffered_after, format="PNG")
                img_after_b64 = base64.b64encode(buffered_after.getvalue()).decode()
            except Exception:
                img_after_b64 = None

            return StructuredResult(
                success=True,
                output=f"UIA execution successful. Output: {captured}" if captured else "UIA execution successful",
                evidence={
                    "screenshot_before": img_before_b64,
                    "screenshot_after": img_after_b64
                }
            ).to_dict()
            
        except Exception as e:
            sys.stdout = old_stdout
            import traceback
            error_msg = traceback.format_exc()
            error_type = type(e).__name__
            
            # Smart Hinting for Ambiguity
            hint = None
            if "match the criteria" in error_msg and "elements" in error_msg:
                 hint = "Multiple windows found. You MUST use 'found_index=0' in connect() to select the first one."
                 error_msg += f"\n[HINT]: {hint}"
            
            logger.error(f"UIA Execution Error: {error_msg}")
            
            return StructuredResult(
                success=False,
                output=output_buffer.getvalue(),
                error=ErrorDetails(
                    type=error_type,
                    details=error_msg,
                    recovery_hint=hint
                )
            ).to_dict()

if __name__ == "__main__":
    executor = UIAExecutor()
    import asyncio
    
    test_code = """
desktop = Desktop(backend="uia")
windows = [w.window_text() for w in desktop.windows()]
print(f"Top level windows: {windows[:5]}")
"""
    asyncio.run(executor.execute(test_code))
