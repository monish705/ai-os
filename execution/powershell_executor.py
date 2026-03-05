import os
import subprocess
import logging

logger = logging.getLogger(__name__)

class PowerShellExecutor:
    def __init__(self):
        self.cwd = os.getcwd()

    async def execute(self, code: str):
        """
        Run a powershell command explicitly
        """
        try:
            # Check for GUI apps to background
            is_gui = any(cmd in code.lower() for cmd in ["notepad", "calc", "explorer", "start "])
            
            import sys
            from models.action_schema import StructuredResult, ErrorDetails

            # Wrap in powershell command
            # We use -ExecutionPolicy Bypass to ensure it runs
            full_command = f'powershell -ExecutionPolicy Bypass -Command "{code.replace('"', '`\"')}"'
            
            if is_gui:
                process = subprocess.Popen(
                    full_command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=self.cwd
                )
                import time
                time.sleep(1.5)
                return StructuredResult(
                    success=True,
                    output=f"Launched background PowerShell process: {code}",
                    evidence={"pid": process.pid, "type": "background_process"}
                ).to_dict()
            
            result = subprocess.run(
                full_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=self.cwd
            )
            
            if result.returncode == 0:
                return StructuredResult(
                    success=True,
                    output=result.stdout + result.stderr,
                    evidence={"exit_code": 0}
                ).to_dict()
            else:
                return StructuredResult(
                    success=False,
                    output=result.stdout,
                    error=ErrorDetails(
                        type="ProcessError", 
                        details=result.stderr,
                        recovery_hint="Check command syntax or permissions"
                    )
                ).to_dict()

        except Exception as e:
            logger.error(f"PowerShell Execution Error: {e}")
            from models.action_schema import StructuredResult, ErrorDetails
            return StructuredResult(
                success=False,
                error=ErrorDetails(type="ExecutionException", details=str(e))
            ).to_dict()
