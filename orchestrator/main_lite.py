"""
Lite Orchestrator - No Memory System (Architecture Test only)

This version removes ALL memory monitoring dependencies to test the
core two-stream architecture (Planner -> Executor) on the target goal.
"""
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.two_stream_caller import TwoStreamModelCaller
from models.action_schema import ModelOutput
from execution.action_router import ActionRouter
from input_capture.screen import ScreenCapture

# Dummy memory manager to replace the real one
class DummyMemoryManager:
    def retrieve(self, query):
        return "Memory system disabled for architecture testing."
    
    def store_failure(self, goal, step, result):
        print(f"[MEMORY] Would store failure: {step['id']}")
        
    def store_completion(self, goal, completed, failed):
        print(f"[MEMORY] Would store completion for goal: {goal}")

class LiteOrchestrator:
    def __init__(self):
        print("[INIT] Initializing Lite Orchestrator (No Memory)...")
        
        # Two-stream model callers
        self.planner = TwoStreamModelCaller(
            model=os.getenv("PLANNER_MODEL", "llama-3.3-70b-versatile"),
            role="planner"
        )
        self.executor = TwoStreamModelCaller(
            model=os.getenv("EXECUTOR_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
            role="executor"
        )
        self.critic = TwoStreamModelCaller(
            model=os.getenv("CRITIC_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
            role="critic"
        )
        
        # Action router for validated execution
        self.router = ActionRouter()
        
        # Dummy memory
        self.memory = DummyMemoryManager()
        
        # Screen capture
        self.screen = ScreenCapture()
        
        self.max_retries = 3
        print("[INIT] Lite Orchestrator ready!")
    
    def run_goal(self, goal: str):
        """Execute a goal through the full pipeline"""
        print(f"[ORCHESTRATOR] Starting goal: {goal}")
        
        # Load relevant memory (Dummy)
        context = self.memory.retrieve(goal)
        system_state = self._get_system_state()
        
        # Planner creates task graph
        print("[PLANNER] Generatng task graph...")
        plan_raw = self.planner.call_simple(f"""
You are a task planner. Create a detailed task graph for this goal.
The goal is creating a system monitoring service.

Goal: {goal}
System State: {system_state}

Output ONLY valid JSON with this structure:
{{
  "goal": "{goal}",
  "steps": [
    {{
      "id": 1,
      "action": "exact action description",
      "depends_on": [],
      "estimated_duration": "seconds"
    }}
  ]
}}
""")
        
        try:
            plan = json.loads(self._clean_json(plan_raw))
            print(f"[PLANNER] Plan created with {len(plan.get('steps', []))} steps")
        except Exception as e:
            print(f"[ERROR] Failed to parse plan: {e}")
            print(f"Raw plan output: {plan_raw}")
            return {"status": "failed", "error": "Plan parsing failed"}
        
        # Execute steps
        completed = {}
        failed = []
        
        for step in plan["steps"]:
            # Check dependencies
            deps_met = all(dep in completed for dep in step.get("depends_on", []))
            if not deps_met:
                failed.append(step)
                print(f"[SKIP] Step {step['id']} dependency not met")
                continue
            
            print(f"\n[STEP {step['id']}] Starting: {step['action']}")
            result = self._execute_step(step, completed, plan)
            
            if result["status"] == "success":
                completed[step["id"]] = result
                print(f"[SUCCESS] Step {step['id']} completed")
            else:
                failed.append(step)
                print(f"[FAILED] Step {step['id']}: {result.get('error', 'Unknown error')}")
                # For testing, we might want to stop on failure or continue
                # Stopping is safer for now
                break
        
        return {"completed": completed, "failed": failed}
    
    def _execute_step(self, step, completed, plan) -> dict:
        """Execute a single step with two-stream architecture"""
        for attempt in range(self.max_retries):
            try:
                print(f"[EXECUTOR] Attempt {attempt + 1}/{self.max_retries}")
                
                # Capture screenshot
                screenshot_b64 = self._get_screenshot()
                
                # Build context
                context = json.dumps({
                    "current_step": step,
                    "completed_steps": list(completed.keys()),
                    "full_plan": plan,
                    "system_state": self._get_system_state(),
                    "attempt": attempt + 1
                })
                
                # Call executor with two-stream
                output: ModelOutput = self.executor.call(
                    context=context,
                    step=step["action"],
                    images=[screenshot_b64] if screenshot_b64 else None
                )
                
                # Log thinking
                print(f"[THINKING] {output.thinking[:300]}...")
                
                # Validate and route action
                print(f"[ACTION] Type: {output.action.action_type}")
                print(f"[ACTION] Target: {output.action.target}")
                print(f"[ACTION] Params: {output.action.params}")
                
                # Execute through router
                print("[ROUTING] Executing...")
                result = self.router.route(output.action)
                
                if result["status"] == "success":
                    print(f"[EXEC SUCCESS] {str(result.get('output', ''))[:100]}")
                    return result
                elif result["status"] == "invalid":
                    print(f"[VALIDATION ERROR] {result['error']}")
                    continue
                else:
                    print(f"[EXEC FAILED] {result.get('error', 'Unknown error')}")
                    if attempt < self.max_retries - 1:
                        continue
                    return result
                    
            except Exception as e:
                print(f"[EXCEPTION] {str(e)}")
                if attempt < self.max_retries - 1:
                    continue
                return {
                    "status": "error",
                    "error": str(e),
                    "output": None
                }
        
        return {
            "status": "failed",
            "error": f"Failed after {self.max_retries} attempts",
            "output": None
        }
    
    def _get_screenshot(self):
        """Capture screenshot, return None if headless"""
        try:
            return self.screen.capture_base64()
        except Exception as e:
            # print(f"[WARNING] Screenshot capture failed: {e}")
            return None
    
    def _get_system_state(self):
        """Get current system state"""
        import subprocess
        try:
            # Basic system info
            result = subprocess.run(
                "uname -a && pwd && whoami",
                shell=True,
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.stdout.strip()
        except:
            return "Unknown system state"
    
    def _clean_json(self, raw: str) -> str:
        """Extract JSON from markdown code blocks"""
        import re
        # Remove markdown code blocks
        cleaned = re.sub(r'```json\s*', '', raw)
        cleaned = re.sub(r'```\s*', '', cleaned)
        return cleaned.strip()
