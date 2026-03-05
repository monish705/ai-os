import pygetwindow as gw
import logging
from typing import Dict, Any

class WindowExecutor:
    def __init__(self):
        self.namespace = {
            "pygetwindow": None,
            "gw": None,
            "logging": None,
            "__builtins__": __builtins__
        }
        import pygetwindow as gw
        import logging
        self.namespace.update({
            "pygetwindow": gw,
            "gw": gw,
            "logging": logging
        })

    async def execute(self, code: str) -> Dict[str, Any]:
        """
        Execute window management code with PERSISTENT STATE.
        example: 'win = gw.getWindowsWithTitle("Notepad")[0]; win.activate()'
        """
        import sys
        from io import StringIO
        
        output_buffer = StringIO()
        old_stdout = sys.stdout
        sys.stdout = output_buffer
        
        try:
            exec(code, self.namespace)
            sys.stdout = old_stdout
            captured = output_buffer.getvalue()
            return {
                "success": True, 
                "output": f"Window operation successful. Output: {captured}" if captured else "Window operation successful", 
                "error": None
            }
        except Exception as e:
            sys.stdout = old_stdout
            logger.error(f"Window Execution Error: {e}")
            return {"success": False, "output": output_buffer.getvalue(), "error": str(e)}
