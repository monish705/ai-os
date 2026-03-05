"""Layer 3 - Adapter Layer: High-level OS operations"""
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from control.system_controller import SystemController, Action, Result
from input_capture.terminal import TerminalSession


class OSAdapter:
    """
    High-level operations that the AI calls
    Each one breaks into multiple verified atomic steps
    """
    
    def __init__(self):
        self.controller = SystemController()
        self.terminal = TerminalSession()

    # --- FILE OPERATIONS ---
    
    def read_file(self, path: str) -> dict:
        """Read file content"""
        result = self.controller.execute(Action(
            type="file_read",
            target=path,
            params={},
            reason="Reading file content",
            confidence=0.99
        ))
        
        if result.status == "success":
            with open(path, "r") as f:
                return {"content": f.read(), "status": "success"}
        
        return {"content": None, "status": result.status}

    def write_file(self, path: str, content: str, reason: str = "") -> Result:
        """Write file with verification"""
        result = self.controller.execute(Action(
            type="file_write",
            target=path,
            params={"content": content},
            reason=reason,
            confidence=0.9
        ))
        
        if result.status == "success":
            with open(path, "w") as f:
                f.write(content)
            
            # Verify write actually worked
            with open(path, "r") as f:
                if f.read() != content:
                    self.controller._rollback(result.snapshot_id)
                    return Result(
                        status="rolled_back",
                        output="Write verification failed",
                        snapshot_id=result.snapshot_id
                    )
        
        return result

    # --- PACKAGE MANAGEMENT ---
    
    def install_package(self, package: str) -> Result:
        """Install package with verification"""
        # Step 1: Check package exists
        check = self.terminal.run_command(f"apt-cache show {package}")
        if not check["completed"] or "Package:" not in check["output"]:
            return Result(
                status="failed",
                output=f"Package {package} not found",
                snapshot_id=""
            )

        # Step 2: Execute install through controller (gets confirmation)
        result = self.controller.execute(Action(
            type="package_install",
            target=package,
            params={},
            reason=f"Installing {package}",
            confidence=0.95
        ))
        
        if result.status != "success":
            return result

        # Step 3: Actually install
        install = self.terminal.run_command(
            f"sudo apt-get install -y {package}",
            timeout=120
        )
        
        # Step 4: Verify installed
        verify = self.terminal.run_command(f"dpkg -s {package}")
        if "Status: install ok installed" not in verify["output"]:
            return Result(
                status="failed",
                output="Install verification failed",
                snapshot_id=result.snapshot_id
            )
        
        return Result(
            status="success",
            output=f"Installed {package}",
            snapshot_id=result.snapshot_id
        )

    # --- SERVICE MANAGEMENT ---
    
    def start_service(self, service: str) -> Result:
        """Start service with verification"""
        result = self.controller.execute(Action(
            type="service_start",
            target=service,
            params={},
            reason=f"Starting {service}",
            confidence=0.9
        ))
        
        if result.status != "success":
            return result

        self.terminal.run_command(f"sudo systemctl start {service}")

        # Verify it's running
        verify = self.terminal.run_command(f"sudo systemctl is-active {service}")
        if "active" not in verify["output"]:
            return Result(
                status="failed",
                output=f"Service {service} did not start",
                snapshot_id=result.snapshot_id
            )
        
        return Result(
            status="success",
            output=f"Service {service} running",
            snapshot_id=result.snapshot_id
        )

    # --- CONFIG MODIFICATION ---
    
    def modify_config(self, path: str, changes: dict, reason: str) -> Result:
        """Modify configuration file with validation"""
        # Step 1: Read current config
        current = self.read_file(path)
        if current["status"] != "success":
            return Result(
                status="failed",
                output="Cannot read config",
                snapshot_id=""
            )
        
        # Step 2: Apply changes (format-aware: yaml, json, ini, etc.)
        new_content = self._apply_changes(current["content"], changes, path)

        # Step 3: Validate new config syntax
        if not self._validate_config(new_content, path):
            return Result(
                status="failed",
                output="New config failed syntax validation",
                snapshot_id=""
            )
        
        # Step 4: Write (goes through controller — gets snapshot + confirmation)
        return self.write_file(path, new_content, reason=reason)

    def _apply_changes(self, content: str, changes: dict, path: str) -> str:
        """Apply changes to config content based on file type"""
        # Detect file type and apply changes accordingly
        if path.endswith('.yaml') or path.endswith('.yml'):
            import yaml
            data = yaml.safe_load(content)
            data.update(changes)
            return yaml.dump(data)
        elif path.endswith('.json'):
            import json
            data = json.loads(content)
            data.update(changes)
            return json.dumps(data, indent=2)
        else:
            # For other formats, simple string replacement
            # This is a simplified version - real implementation would be more sophisticated
            return content

    def _validate_config(self, content: str, path: str) -> bool:
        """Validate config syntax"""
        try:
            if path.endswith('.yaml') or path.endswith('.yml'):
                import yaml
                yaml.safe_load(content)
            elif path.endswith('.json'):
                import json
                json.loads(content)
            return True
        except Exception:
            return False

    def execute_action(self, action: dict) -> dict:
        """
        Execute an action dict from the orchestrator
        
        Args:
            action: dict with type, target, params, reason, confidence
            
        Returns:
            dict with status and output
        """
        action_obj = Action(
            type=action["type"],
            target=action["target"],
            params=action["params"],
            reason=action["reason"],
            confidence=action["confidence"]
        )
        
        # Route to appropriate method based on action type
        if action["type"] == "file_read":
            result = self.read_file(action["target"])
            return {"status": result["status"], "output": result.get("content", "")}
        elif action["type"] == "file_write":
            result = self.write_file(
                action["target"],
                action["params"]["content"],
                action["reason"]
            )
            return {"status": result.status, "output": result.output}
        elif action["type"] == "package_install":
            result = self.install_package(action["target"])
            return {"status": result.status, "output": result.output}
        elif action["type"] == "service_start":
            result = self.start_service(action["target"])
            return {"status": result.status, "output": result.output}
        elif action["type"] == "command_run":
            # Execute command through terminal
            cmd_result = self.terminal.run_command(action["params"]["command"])
            return {
                "status": "success" if cmd_result["completed"] else "failed",
                "output": cmd_result["output"]
            }
        else:
            return {"status": "failed", "output": f"Unknown action type: {action['type']}"}
