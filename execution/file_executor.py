import os
import logging

logger = logging.getLogger(__name__)

class FileExecutor:
    """
    Executor for direct filesystem operations.
    Prevents the need for inefficient 'echo >>' bash commands.
    """
    def __init__(self):
        self.root = os.getcwd()

    async def execute(self, code: str):
        """
        Execute file operations. 
        Expects a Python-like interface or a specific JSON-wrapped command.
        
        Supported 'code' formats:
        1. write:path|content
        2. read:path
        """
        try:
            if code.startswith("write:"):
                # Format: write:relative/path/to/file|file_content
                parts = code[6:].split("|", 1)
                if len(parts) < 2:
                    return {"success": False, "error": "Invalid write format. Use 'write:path|content'"}
                
                path = os.path.expandvars(parts[0].strip())
                content = parts[1]
                
                # Ensure directory exists
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                
                return {"success": True, "output": f"Successfully wrote {len(content)} chars to {path}"}
            
            elif code.startswith("read:"):
                path = os.path.expandvars(code[5:].strip())
                if not os.path.exists(path):
                    return {"success": False, "error": f"File not found: {path}"}
                
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                return {"success": True, "output": content}
            
            else:
                return {"success": False, "error": "Unknown file command. Use 'write:path|content' or 'read:path'"}
                
        except Exception as e:
            logger.error(f"File Execution Error: {e}")
            return {"success": False, "error": str(e)}
