import psutil
import logging
import os
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ProcessExecutor:
    async def execute(self, code: str) -> Dict[str, Any]:
        """
        Execute process management code.
        Example code: 'output = [p.name() for p in psutil.process_iter() if "word" in p.name().lower()]'
        """
        namespace = {
            "psutil": psutil,
            "os": os,
            "__builtins__": __builtins__
        }
        try:
            exec(code, namespace)
            output = namespace.get("output", "Process operation successful")
            return {"success": True, "output": output, "error": None}
        except Exception as e:
            logger.error(f"Process Execution Error: {e}")
            return {"success": False, "output": None, "error": str(e)}
