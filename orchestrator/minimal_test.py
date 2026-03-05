"""
Minimal Orchestrator for Testing Two-Stream Architecture

This version removes the memory system to test the core architecture.
"""
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.two_stream_caller import TwoStreamModelCaller
from execution.action_router import ActionRouter
from input_capture.screen import ScreenCapture


class MinimalOrchestrator:
    def __init__(self):
        print("[INIT] Initializing minimal orchestrator...")
        
        # Two-stream model callers
        self.executor = TwoStreamModelCaller(
            model=os.getenv("EXECUTOR_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
            role="executor"
        )
        
        # Action router
        self.router = ActionRouter()
        
        # Screen capture
        self.screen = ScreenCapture()
        
        self.max_retries = 3
        print("[INIT] Minimal orchestrator ready!")
    
    def run_goal(self, goal: str):
        """Execute a goal - simplified version"""
        print(f"\n[ORCHESTRATOR] Starting goal: {goal}")
        
        # Simple single-step execution for testing
        step = {"id": 1, "action": goal}
        
        result = self._execute_step(step, {}, {})
        
        if result["status"] == "success":
            print(f"[SUCCESS] Goal completed!")
            return {"status": "success", "result": result}
        else:
            print(f"[FAILED] Goal failed: {result.get('error', 'Unknown error')}")
            return {"status": "failed", "error": result.get("error")}
    
    def _execute_step(self, step, completed, plan) -> dict:
        """Execute a single step with two-stream architecture"""
        for attempt in range(self.max_retries):
            try:
                print(f"\n[EXECUTOR] Attempt {attempt + 1}/{self.max_retries}")
                print(f"[EXECUTOR] Step: {step['action']}")
                
                # Capture screenshot
                screenshot_b64 = self._get_screenshot()
                
                # Build simple context
                context = f"System: Ubuntu Linux\nTask: {step['action']}"
                
                # Call executor with two-stream
                print("[EXECUTOR] Calling model...")
                output = self.executor.call(
                    context=context,
                    step=step["action"],
                    images=[screenshot_b64] if screenshot_b64 else None
                )
                
                # Log thinking
                print(f"\n[THINKING] {output.thinking[:300]}...")
                
                # Show action
                print(f"\n[ACTION] Type: {output.action.action_type}")
                print(f"[ACTION] Target: {output.action.target}")
                print(f"[ACTION] Confidence: {output.action.confidence:.2f}")
                print(f"[ACTION] Reason: {output.action.reason}")
                
                # Check confidence
                if output.action.confidence < 0.7:
                    print(f"[WARNING] Low confidence: {output.action.confidence:.2f}")
                
                # Execute through router
                print(f"\n[ROUTING] Executing action...")
                result = self.router.route(output.action)
                
                print(f"[RESULT] Status: {result['status']}")
                if result.get('output'):
                    print(f"[RESULT] Output: {result['output'][:200]}")
                if result.get('error'):
                    print(f"[RESULT] Error: {result['error']}")
                
                if result["status"] == "success":
                    return result
                elif result["status"] == "invalid":
                    print(f"[VALIDATION ERROR] {result['error']}")
                    continue
                else:
                    if attempt < self.max_retries - 1:
                        print(f"[RETRY] Attempt {attempt + 1} failed, retrying...")
                        continue
                    return result
                    
            except Exception as e:
                print(f"[EXCEPTION] {str(e)}")
                import traceback
                traceback.print_exc()
                if attempt < self.max_retries - 1:
                    continue
                return {"status": "error", "error": str(e)}
        
        return {"status": "failed", "error": f"Failed after {self.max_retries} attempts"}
    
    def _get_screenshot(self):
        """Capture screenshot"""
        try:
            return self.screen.capture_base64()
        except Exception as e:
            print(f"[WARNING] Screenshot failed: {e}")
            return None
