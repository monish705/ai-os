"""Layer 1 - Input Capture: Terminal session via PTY"""
import pty
import os
import select
import time
import re
import signal


class TerminalSession:
    """Uses a pseudo-terminal (pty) — the AI gets EXACTLY what a real terminal sees"""
    
    # Common interactive prompts to detect
    INTERACTIVE_PROMPTS = [
        r'Password:',
        r'password:',
        r'\[Y/n\]',
        r'\[y/N\]',
        r'Are you sure\?',
        r'Do you want to continue\?',
        r'Press any key to continue',
        r'Enter passphrase',
    ]
    
    def __init__(self):
        self.master_fd, self.slave_fd = pty.openpty()
        self.pid = os.fork()
        
        if self.pid == 0:  # Child process
            os.close(self.master_fd)
            os.setsid()
            # Replace child with bash
            os.execvp("/bin/bash", ["/bin/bash"])

    def send(self, command: str):
        """Send command to the terminal"""
        os.write(self.master_fd, (command + "\n").encode())

    def send_interrupt(self):
        """Send Ctrl+C (SIGINT) to running process"""
        os.kill(self.pid, signal.SIGINT)

    def read_output(self, timeout=5) -> str:
        """
        Read all available output until timeout with no new data
        
        Args:
            timeout: Seconds to wait for output
            
        Returns:
            Terminal output as string
        """
        output = ""
        while True:
            ready, _, _ = select.select([self.master_fd], [], [], timeout)
            if not ready:
                break  # No more output
            
            data = os.read(self.master_fd, 4096)
            if not data:
                break
                
            output += data.decode("utf-8", errors="replace")
        
        return output

    def detect_interactive_prompt(self, output: str) -> dict:
        """
        Detect if output contains an interactive prompt
        
        Args:
            output: Terminal output to check
            
        Returns:
            dict with detected=bool, prompt_type=str, suggestion=str
        """
        for pattern in self.INTERACTIVE_PROMPTS:
            if re.search(pattern, output, re.IGNORECASE):
                return {
                    "detected": True,
                    "prompt_type": pattern,
                    "suggestion": self._get_prompt_suggestion(pattern),
                    "output": output
                }
        
        return {"detected": False, "prompt_type": None, "suggestion": None, "output": output}

    def _get_prompt_suggestion(self, prompt_pattern: str) -> str:
        """Get suggested response for common prompts"""
        suggestions = {
            r'Password:': "NEEDS_PASSWORD",
            r'password:': "NEEDS_PASSWORD",
            r'\[Y/n\]': "Y",
            r'\[y/N\]': "N",
            r'Are you sure\?': "yes",
            r'Do you want to continue\?': "yes",
            r'Press any key to continue': " ",
        }
        return suggestions.get(prompt_pattern, "UNKNOWN_PROMPT")

    def run_command(self, command: str, timeout=30, auto_confirm=False) -> dict:
        """
        Send command, wait for output, detect completion via prompt return
        
        Args:
            command: Command to execute
            timeout: Maximum seconds to wait
            auto_confirm: If True, automatically answer Y to confirmation prompts
            
        Returns:
            dict with output, completed status, and interactive_prompt info
        """
        # Uses a unique marker to know when command is done
        marker = "__CMD_DONE_" + str(time.time()).replace(".", "")
        self.send(f"{command}; echo {marker}")

        output = ""
        start = time.time()
        interactive_detected = False
        
        while time.time() - start < timeout:
            chunk = self.read_output(timeout=1)
            output += chunk
            
            if marker in output:
                break  # Command finished
            
            # Check for interactive prompts
            prompt_check = self.detect_interactive_prompt(output)
            if prompt_check["detected"] and not interactive_detected:
                interactive_detected = True
                
                # Auto-respond if enabled
                if auto_confirm and prompt_check["suggestion"] in ["Y", "yes"]:
                    self.send(prompt_check["suggestion"])
                    continue
                else:
                    # Return early with prompt info
                    return {
                        "output": output,
                        "completed": False,
                        "interactive_prompt": prompt_check,
                        "needs_input": True
                    }

        # Strip the marker from output
        output = output.replace(marker, "").strip()
        
        return {
            "output": output, 
            "completed": marker in output,
            "interactive_prompt": None,
            "needs_input": False
        }

    def respond_to_prompt(self, response: str):
        """Send response to an interactive prompt"""
        self.send(response)

    def close(self):
        """Close the terminal session"""
        try:
            os.kill(self.pid, signal.SIGTERM)
            os.waitpid(self.pid, 0)
        except:
            pass
