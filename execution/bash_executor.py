import os
import subprocess
import logging

logger = logging.getLogger(__name__)

class BashExecutor:
    def __init__(self):
        self.cwd = os.getcwd()

    async def execute(self, code: str):
        """
        Run a bash/powershell command
        
        Args:
            code: Command string
            
        Returns:
            Execution result dict
        """
        try:
            # Check if we should run in background (GUI apps on Windows)
            # Use 'start' or common GUI apps
            is_gui = any(cmd in code.lower() for cmd in ["notepad", "calc", "explorer", "start "])
            
            if is_gui:
                # Use Popen to background the process
                process = subprocess.Popen(
                    code,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=self.cwd
                )
                import time
                time.sleep(1.5)
                return {
                    "success": True,
                    "output": f"Launched background process: {code}",
                    "pid": process.pid
                }
            
            result = subprocess.run(
                code,
                shell=True,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=self.cwd
            )
            
            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr,
                "error": result.stderr if result.returncode != 0 else None,
                "exit_code": result.returncode
            }
        except Exception as e:
            logger.error(f"Bash Execution Error: {e}")
            return {
                "success": False,
                "output": None,
                "error": str(e)
            }
