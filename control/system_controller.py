"""Layer 2 - Control Layer: Policy enforcement, snapshots, and rollback"""
import yaml
import hashlib
import json
import subprocess
import time
from dataclasses import dataclass
from enum import Enum


class AutonomyTier(Enum):
    AUTONOMOUS = 1
    CONFIRM = 2
    HUMAN_LOOP = 3


@dataclass
class Action:
    type: str  # "file_write", "command_run", "package_install", etc.
    target: str  # What it acts on
    params: dict  # Specific parameters
    reason: str  # WHY this action (for audit trail)
    confidence: float  # Model's confidence 0-1


@dataclass
class Result:
    status: str  # "success", "failed", "blocked", "rolled_back", "needs_human"
    output: str  # What happened
    snapshot_id: str  # For rollback


class SystemController:
    def __init__(self, policy_path="policies/default_policy.yaml"):
        with open(policy_path) as f:
            self.policy = yaml.safe_load(f)
        
        self.history = []
        self.snapshots = {}
        self.min_confidence = 0.7
        
        # Reverse action map for rollback
        self.reverse_actions = {
            "package_install": "package_uninstall",
            "service_start": "service_stop",
            "service_stop": "service_start",
            "file_write": "file_restore",
            "file_delete": "file_restore",
            "config_modify": "config_restore",
        }

    def execute(self, action: Action) -> Result:
        """
        Execute an action through the policy-enforced control layer
        
        Steps:
        1. Policy check
        2. Autonomy tier check
        3. Confidence check
        4. Snapshot before acting
        5. Execute in sandbox
        6. Verify result
        7. Log to history
        """
        # === STEP 1: Policy check ===
        tier = self._get_tier(action.type)
        if tier is None:
            return Result(
                status="blocked", 
                output=f"Action type '{action.type}' not in policy", 
                snapshot_id=""
            )
        
        if self._is_blocked(action):
            return Result(
                status="blocked", 
                output="Blocked by policy", 
                snapshot_id=""
            )

        # === STEP 2: Autonomy tier check ===
        if tier == AutonomyTier.CONFIRM:
            # In real system, this sends to user and waits
            approved = self._request_confirmation(action)
            if not approved:
                return Result(
                    status="user_denied", 
                    output="User declined", 
                    snapshot_id=""
                )
        
        if tier == AutonomyTier.HUMAN_LOOP:
            approved = self._request_human_approval(action)
            if not approved:
                return Result(
                    status="human_denied", 
                    output="Human approval denied", 
                    snapshot_id=""
                )

        # === STEP 3: Confidence check ===
        if action.confidence < self.min_confidence:
            return Result(
                status="needs_human", 
                output=f"Confidence {action.confidence} below threshold", 
                snapshot_id=""
            )

        # === STEP 4: Snapshot before acting ===
        snapshot_id = self._create_snapshot(action)

        # === STEP 5: Execute (will be connected to adapter) ===
        try:
            output = self._execute_in_sandbox(action)
        except Exception as e:
            self._rollback(snapshot_id, action)
            return Result(
                status="rolled_back", 
                output=f"Error: {e}", 
                snapshot_id=snapshot_id
            )

        # === STEP 6: Verify result ===
        if not self._verify(action, output):
            self._rollback(snapshot_id, action)
            return Result(
                status="rolled_back", 
                output="Verification failed", 
                snapshot_id=snapshot_id
            )

        # === STEP 7: Log to history ===
        result = Result(status="success", output=output, snapshot_id=snapshot_id)
        self.history.append({
            "action": action, 
            "result": result, 
            "time": time.time()
        })
        
        return result

    def _get_tier(self, action_type: str) -> AutonomyTier:
        """Determine autonomy tier for action type"""
        if action_type in self.policy["autonomy"]["tier_autonomous"]:
            return AutonomyTier.AUTONOMOUS
        elif action_type in self.policy["autonomy"]["tier_confirm"]:
            return AutonomyTier.CONFIRM
        elif action_type in self.policy["autonomy"]["tier_human_loop"]:
            return AutonomyTier.HUMAN_LOOP
        return None

    def _is_blocked(self, action: Action) -> bool:
        """Check if action is blocked by policy"""
        # Check blocked paths
        for blocked_path in self.policy["blocked_paths"]:
            if action.target and action.target.startswith(blocked_path):
                return True
        
        # Check blocked commands
        if action.type == "command_run":
            command = action.params.get("command", "")
            for blocked_cmd in self.policy["blocked_commands"]:
                if blocked_cmd in command:
                    return True
        
        return False

    def _request_confirmation(self, action: Action) -> bool:
        """Request user confirmation (tier_confirm)"""
        # TODO: Integrate with GUI for real confirmation
        # For now, auto-approve (will be replaced with GUI integration)
        print(f"[CONFIRM NEEDED] {action.type}: {action.target} - {action.reason}")
        return True

    def _request_human_approval(self, action: Action) -> bool:
        """Request explicit human approval (tier_human_loop)"""
        # TODO: Integrate with GUI for real approval
        # For now, auto-deny critical actions
        print(f"[HUMAN APPROVAL NEEDED] {action.type}: {action.target} - {action.reason}")
        return False  # Always deny until GUI is connected

    def _create_snapshot(self, action: Action) -> str:
        """
        Create snapshot before action for rollback capability
        
        For file operations: snapshot the file content
        For package operations: record package name
        For service operations: record service state
        """
        sid = hashlib.sha256(
            f"{action.type}:{action.target}:{time.time()}".encode()
        ).hexdigest()[:12]
        
        if action.type.startswith("file_"):
            try:
                with open(action.target, "rb") as f:
                    self.snapshots[sid] = {
                        "type": "file", 
                        "path": action.target, 
                        "content": f.read(),
                        "action": action
                    }
            except FileNotFoundError:
                self.snapshots[sid] = {
                    "type": "file_new", 
                    "path": action.target,
                    "action": action
                }
        elif action.type == "package_install":
            self.snapshots[sid] = {
                "type": "package",
                "package": action.target,
                "action": action
            }
        elif action.type in ["service_start", "service_stop"]:
            self.snapshots[sid] = {
                "type": "service",
                "service": action.target,
                "previous_state": self._get_service_state(action.target),
                "action": action
            }
        
        return sid

    def _rollback(self, snapshot_id: str, action: Action = None):
        """
        Rollback to snapshot using reverse action map
        
        Args:
            snapshot_id: Snapshot to rollback to
            action: Original action (optional, for context)
        """
        snap = self.snapshots.get(snapshot_id)
        if not snap:
            return
        
        print(f"[ROLLBACK] Reverting {snap['type']} action...")
        
        if snap["type"] == "file":
            # Restore file content
            with open(snap["path"], "wb") as f:
                f.write(snap["content"])
        
        elif snap["type"] == "file_new":
            # File didn't exist before, remove it
            import os
            try:
                os.remove(snap["path"])
            except:
                pass
        
        elif snap["type"] == "package":
            # Uninstall package
            try:
                subprocess.run(
                    ["sudo", "apt-get", "remove", "-y", snap["package"]],
                    capture_output=True,
                    timeout=60
                )
                print(f"[ROLLBACK] Uninstalled package: {snap['package']}")
            except Exception as e:
                print(f"[ROLLBACK ERROR] Failed to uninstall {snap['package']}: {e}")
        
        elif snap["type"] == "service":
            # Restore service state
            try:
                if snap["previous_state"] == "active":
                    subprocess.run(["sudo", "systemctl", "start", snap["service"]])
                else:
                    subprocess.run(["sudo", "systemctl", "stop", snap["service"]])
                print(f"[ROLLBACK] Restored service {snap['service']} to {snap['previous_state']}")
            except Exception as e:
                print(f"[ROLLBACK ERROR] Failed to restore service {snap['service']}: {e}")

    def _get_service_state(self, service: str) -> str:
        """Get current state of a service"""
        try:
            result = subprocess.run(
                ["systemctl", "is-active", service],
                capture_output=True,
                text=True
            )
            return result.stdout.strip()
        except:
            return "unknown"

    def _execute_in_sandbox(self, action: Action) -> str:
        """
        Execute action - will be connected to adapter layer
        
        NOTE: This is called by the adapter's execute_action method,
        not directly. The adapter handles the actual execution.
        """
        # This is a stub that will be overridden when adapter is connected
        return f"Executed {action.type} on {action.target}"

    def _verify(self, action: Action, output: str) -> bool:
        """Verify action succeeded (placeholder - will be enhanced)"""
        # Basic verification - can be enhanced per action type
        return "error" not in output.lower() and "failed" not in output.lower()
