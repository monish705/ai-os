"""Layer 7 - Orchestrator: Task graph execution with Planner → Executor → Critic"""
import json
import asyncio
import time
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.api import planner, executor, critic
from adapters.os_adapter import OSAdapter
from memory.manager import MemoryManager
from input_capture.screen import ScreenCapture


class Orchestrator:
    def __init__(self):
        self.adapter = OSAdapter()
        self.memory = MemoryManager()
        self.screen = ScreenCapture()
        self.max_retries = 3

    def run_goal(self, goal: str):
        """
        Execute a goal through the full pipeline
        
        Steps:
        1. Load relevant memory
        2. Planner creates task graph
        3. Execute steps in order (respecting dependencies)
        4. Store outcomes in memory
        """
        # === 1. Load relevant memory ===
        context = self.memory.retrieve(goal)
        system_state = self._get_system_state()

        # === 2. Planner creates task graph ===
        plan_input = json.dumps({
            "goal": goal,
            "system_state": system_state,
            "relevant_memory": context,
            "available_tools": self._get_available_tools()
        })
        
        plan_raw = planner.call([plan_input])
        plan = json.loads(self._clean_json(plan_raw))

        # === 3. Execute steps in order (respecting dependencies) ===
        completed = {}  # step_id -> result
        failed = []

        for step in plan["steps"]:
            # Check dependencies are met
            deps_met = all(dep in completed for dep in step["depends_on"])
            if not deps_met:
                failed.append(step)
                continue

            result = self._execute_step(step, completed, plan)
            
            if result["status"] == "success":
                completed[step["id"]] = result
            else:
                failed.append(step)
                # If this step is blocking others, we might need to replan
                self.memory.store_failure(goal, step, result)

        # === 4. Store outcomes in memory ===
        self.memory.store_completion(goal, completed, failed)
        
        return {"completed": completed, "failed": failed}

    def _execute_step(self, step, completed, plan) -> dict:
        """Execute a single step with retry logic and vision support"""
        for attempt in range(self.max_retries):
            # ✅ VISION: Capture current screenshot
            screenshot_b64 = self._get_screenshot()
            
            # Build context for executor
            exec_context = json.dumps({
                "current_step": step,
                "completed_steps": completed,
                "full_plan": plan,
                "system_state": self._get_system_state(),
                "attempt": attempt + 1,
                "screenshot_available": screenshot_b64 is not None
            })

            # ✅ VISION: Executor can SEE the screen
            action_raw = executor.call([exec_context], images=[screenshot_b64] if screenshot_b64 else None)
            action = json.loads(self._clean_json(action_raw))
            
            # ✅ VISION: Critic reviews BEFORE execution with screenshot
            critic_input = json.dumps({
                "step": step,
                "proposed_action": action,
                "phase": "pre_execution",
                "screenshot_available": screenshot_b64 is not None
            })
            
            verdict_raw = critic.call([critic_input], images=[screenshot_b64] if screenshot_b64 else None)
            verdict = json.loads(self._clean_json(verdict_raw))

            if not verdict["approved"]:
                # Critic rejected — retry with feedback
                print(f"[CRITIC REJECTED PRE] {verdict['reason']}")
                continue

            # Execute through the adapter (which goes through controller)
            result = self.adapter.execute_action(action)

            # ✅ VISION: Capture AFTER screenshot to verify changes
            screenshot_after_b64 = self._get_screenshot()

            # ✅ VISION: Critic reviews AFTER execution with before/after screenshots
            post_input = json.dumps({
                "step": step,
                "action": action,
                "result": result,
                "phase": "post_execution",
                "screenshots_available": True
            })
            
            # Pass both before and after screenshots for comparison
            post_images = []
            if screenshot_b64:
                post_images.append(screenshot_b64)
            if screenshot_after_b64:
                post_images.append(screenshot_after_b64)
            
            post_verdict = json.loads(self._clean_json(
                critic.call([post_input], images=post_images if post_images else None)
            ))
            
            if post_verdict["approved"]:
                # Success — save procedure if multi-step worked
                self.memory.maybe_save_procedure(step, action, result)
                return {"status": "success", "action": action, "result": result}
            
            # Post-execution failed — retry
            print(f"[CRITIC REJECTED POST] {post_verdict['reason']}")
        
        return {"status": "failed", "action": action, "reason": "Max retries exceeded"}

    def _get_screenshot(self) -> str:
        """
        Capture current screenshot as base64
        
        Returns:
            Base64-encoded PNG screenshot, or None if capture fails
        """
        try:
            return self.screen.capture()
        except Exception as e:
            print(f"[WARNING] Screenshot capture failed: {e}")
            return None

    def _clean_json(self, raw: str) -> str:
        """Strip markdown code fences if model adds them"""
        cleaned = raw.replace("```json", "").replace("```", "").strip()
        
        # If still not valid JSON, try to extract JSON from text
        try:
            json.loads(cleaned)
            return cleaned
        except json.JSONDecodeError:
            # Try to find JSON in the text
            start = cleaned.find('{')
            end = cleaned.rfind('}') + 1
            if start != -1 and end > start:
                return cleaned[start:end]
            return cleaned

    def _get_system_state(self) -> dict:
        """Get current system state"""
        return {
            "timestamp": time.time(),
            "platform": "ubuntu",
            "available_memory": "unknown",  # TODO: Implement
            "running_services": []  # TODO: Implement
        }

    def _get_available_tools(self) -> list:
        """List available tools for the AI"""
        return [
            "file_read",
            "file_write",
            "package_install",
            "service_start",
            "service_stop",
            "command_run",
            "web_browse",
            "screenshot",
            "mouse_click",
            "keyboard_type"
        ]
