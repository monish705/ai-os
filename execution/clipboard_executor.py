import pyperclip
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ClipboardExecutor:
    async def execute(self, code: str) -> Dict[str, Any]:
        """
        Execute clipboard operations.
        Example code: 'pyperclip.copy("Direct from AI-OS")' or 'text = pyperclip.paste()'
        """
        namespace = {
            "pyperclip": pyperclip,
            "__builtins__": __builtins__
        }
        try:
            # Support both direct commands and returning values if needed
            # We'll stick to exec but we can capture output via namespace
            exec(code, namespace)
            # If the user wants to get the paste value, they should assign it to 'output'
            output = namespace.get("output", "Clipboard operation successful")
            return {"success": True, "output": output, "error": None}
        except Exception as e:
            logger.error(f"Clipboard Execution Error: {e}")
            return {"success": False, "output": None, "error": str(e)}
