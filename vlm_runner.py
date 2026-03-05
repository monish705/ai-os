import os
import json
import base64
import asyncio
import pyautogui
import logging
from io import BytesIO
from typing import Dict, Any
from dotenv import load_dotenv
import nest_asyncio
from execution.action_router import ActionRouterV3
from models.planner import PlannerKimi, PlannerDeepSeek, PlannerGroq

load_dotenv()
nest_asyncio.apply()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VLMRunner")

class VLMRunner:
    def __init__(self, model_type="groq"):
        self.router = ActionRouterV3(enable_policy=False, enable_critic=False)
        self.history = []
        if model_type == "kimi":
            self.planner = PlannerKimi()
        elif model_type == "groq":
            self.planner = PlannerGroq()
        else:
            self.planner = PlannerDeepSeek()
        
        # Tool success stats (mock for standalone)
        self.tool_stats = {
            "bash": {"success_rate": 0.95},
            "uia": {"success_rate": 0.85},
            "com": {"success_rate": 0.90},
            "browser": {"success_rate": 0.95},
            "window": {"success_rate": 0.98},
            "reflex": {"success_rate": 0.92},
            "clipboard": {"success_rate": 1.0},
            "keyboard": {"success_rate": 0.95},
            "process": {"success_rate": 0.99},
            "file": {"success_rate": 1.0},
            "powershell": {"success_rate": 0.95}
        }

    def capture_screenshot(self):
        """Capture screen as base64"""
        screenshot = pyautogui.screenshot()
        buffered = BytesIO()
        screenshot.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()

    async def run_task(self, task_desc: str):
        print(f"\n[VLM RUNNER] Starting task: {task_desc}")
        max_turns = 20
        turn = 0
        
        while turn < max_turns:
            turn += 1
            print(f"\n[TURN {turn}/{max_turns}]")
            # 1. Capture State
            screenshot = self.capture_screenshot()
            
            # Get focused window to help the VLM
            import pygetwindow as gw
            focused_window = gw.getActiveWindow()
            app_name = focused_window.title if focused_window else "Desktop"
            
            context = {"app": app_name, "os": "Windows", "is_focused": True if focused_window else False}
            
            # Format history for planner
            history_str = "\n".join(self.history[-10:]) if self.history else "None yet."
            
            # 2. Plan with VLM
            print(f"[VLM RUNNER] Active Window: '{app_name}'")
            print("[VLM RUNNER] Planning next step...")
            raw_plan = await self.planner.call(task_desc, screenshot, context, self.tool_stats, history=history_str)
            
            try:
                plan_data = json.loads(raw_plan)
            except Exception as e:
                logger.error(f"Failed to parse planner output: {raw_plan}")
                self.history.append(f"Failed to parse JSON response.")
                break
            
            tool = plan_data.get("tool", "").strip().lower()
            reasoning = plan_data.get("reasoning")
            steps = plan_data.get("plan", [])
            
            if tool == "complete" or plan_data.get("status") == "complete":
                print(f"\n[VLM RUNNER] Task marked as COMPLETE.")
                print(f"[VLM RUNNER] Final Reasoning: {reasoning}")
                return
            
            if not steps:
                print(f"[VLM RUNNER] No more steps provided. Breaking.")
                break
                
            print(f"[VLM RUNNER] Tool: {tool}")
            print(f"[VLM RUNNER] Reasoning: {reasoning}")
            
            # 3. Execute Semantic Plan (Fix: No more raw code execution)
            PLAN_TO_SCHEMA_MAP = {
                "click_element": "mouse_click",
                "type_text": "keyboard_type",
                "shortcut": "shortcut",
                "open_app": "open_app",
                "file": "file_list",
                "wait": "wait",
                "complete": "done" # Special handler
            }

            for step in steps:
                action_name = step.get("action")
                params = step.get("params", {})
                verify = step.get("verify", "")
                
                print(f"[VLM RUNNER] Action: {action_name} | Params: {params} | Verify: {verify}")
                
                mapped_type = PLAN_TO_SCHEMA_MAP.get(action_name, action_name)
                
                # Construct payload for Router
                action_payload = {
                    "action_type": mapped_type,
                    "params": params,
                    "target": params.get("label") or params.get("text") or params.get("app_name") or "system",
                    "reason": reasoning or "No reason provided",
                    "confidence": 1.0
                }
                
                # Execute via Router (which now handles Semantic Fallback Chains)
                result = await self.router.route_dict(action_payload)
                
                status = result.get('status', 'failed')
                success_str = "SUCCESS" if status == 'success' else "FAILED"
                output_str = result.get('output') or result.get('error')
                
                # Log to history
                hist_entry = f"- Action: {action_name} | Params: {params} | Result: {success_str} | Info: {str(output_str)[:100]}"
                self.history.append(hist_entry)
                
                print(f"[VLM RUNNER] Result Status: {status}")
                if result.get("output"):
                    print(f"[VLM RUNNER] Output: {str(result.get('output'))[:200]}...")
                if result.get("error"):
                    print(f"[VLM RUNNER] Error: {result.get('error')}")
                    # Stop on error?
                    if status in ['error', 'failed']:
                        print("[VLM RUNNER] Action failed. Stopping plan execution.")
                        break

            # Check for completion
            if plan_data.get("status") == "complete":
                print("[VLM RUNNER] Task marked as COMPLETE by VLM.")
                break
                
            await asyncio.sleep(2)

if __name__ == "__main__":
    import sys
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Open Notepad and type 'System Mastery Complete'"
    
    # Initialize runner BEFORE the loop starts to avoid Playwright Sync conflict
    runner = VLMRunner(model_type="groq")
    
    try:
        asyncio.run(runner.run_task(task))
    except RuntimeError:
        # Fallback if an event loop is already running (e.g. in some shells)
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import threading
            # If loop is already running, we can't easily wait for it synchronously here without nesting
            # But nest_asyncio is already applied at the top, so run_until_complete might work.
            loop.run_until_complete(runner.run_task(task))
        else:
            loop.run_until_complete(runner.run_task(task))
