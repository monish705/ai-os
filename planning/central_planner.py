"""
Central Planner - Hierarchical Task Planning and Execution

This is the brain that:
1. Decomposes high-level goals into subtasks
2. Delegates execution to GAIAAgent
3. Gets feedback from Critic
4. Adapts plan based on results
"""
import os
import sys
import json
import time
from typing import List, Optional, Dict, Any
from datetime import datetime

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from groq import Groq
from planning.task_types import (
    Subtask, SubtaskDomain, SubtaskStatus,
    ExecutionPlan, CriticFeedback, PlanResult
)

# Import GAIAAgent for execution (lazy to avoid circular imports)
GAIA_AGENT = None
def get_gaia_agent():
    global GAIA_AGENT
    if GAIA_AGENT is None:
        from gaia_agent import GAIAAgent
        GAIA_AGENT = GAIAAgent(enable_memory=True, enable_critic=False, enable_policy=True, max_steps=10)
    return GAIA_AGENT


class CentralPlanner:
    """
    Hierarchical planner that decomposes goals, executes subtasks, and adapts based on feedback.
    
    Architecture:
        User Goal → Decompose → Subtasks → Execute (GAIAAgent) → Critic Feedback → Adapt → Repeat
    """
    
    def __init__(self, model: str = "llama-3.3-70b-versatile"):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model
        self.current_plan: Optional[ExecutionPlan] = None
        
    def run(self, goal: str, max_subtasks: int = 10) -> PlanResult:
        """
        Main entry point: decompose goal, execute subtasks, return result.
        
        Args:
            goal: High-level user goal
            max_subtasks: Maximum subtasks to create
            
        Returns:
            PlanResult with success status and summary
        """
        start_time = time.time()
        print(f"\n🎯 CENTRAL PLANNER: Received goal")
        print(f"   Goal: {goal[:100]}...")
        
        # Step 1: Decompose goal into subtasks
        self.current_plan = self.decompose(goal, max_subtasks)
        print(f"   📋 Created {len(self.current_plan.subtasks)} subtasks")
        
        # Step 2: Execute each subtask
        self.current_plan.status = "executing"
        total_steps = 0
        
        while not self.current_plan.is_complete():
            subtask = self.current_plan.get_next_subtask()
            if subtask is None:
                # All remaining subtasks have unmet dependencies
                print("   ⚠️ No executable subtasks (dependency deadlock or all done)")
                break
                
            print(f"\n   ▶ Executing subtask {subtask.id}: {subtask.description[:50]}...")
            subtask.status = SubtaskStatus.IN_PROGRESS
            
            # Execute via GAIAAgent
            result = self._execute_subtask(subtask)
            total_steps += 1
            
            # Get critic feedback
            feedback = self._get_critic_feedback(subtask, result)
            
            if feedback.success:
                subtask.status = SubtaskStatus.COMPLETED
                subtask.result = result.get("output", "Completed successfully")
                print(f"   ✅ Subtask {subtask.id} completed")
            else:
                if subtask.retry_count < subtask.max_retries and feedback.should_retry:
                    subtask.retry_count += 1
                    subtask.status = SubtaskStatus.PENDING
                    print(f"   🔄 Subtask {subtask.id} will retry ({subtask.retry_count}/{subtask.max_retries})")
                else:
                    subtask.status = SubtaskStatus.FAILED
                    subtask.error = feedback.reasoning
                    print(f"   ❌ Subtask {subtask.id} failed: {feedback.reasoning[:50]}...")
        
        # Step 3: Finalize
        self.current_plan.status = "completed" if self.current_plan.is_complete() else "failed"
        self.current_plan.completed_at = datetime.now()
        
        duration = time.time() - start_time
        summary = self._generate_summary()
        
        return PlanResult(
            success=self.current_plan.status == "completed",
            goal=goal,
            summary=summary,
            subtask_results=[
                {"id": st.id, "status": st.status.value, "result": st.result, "error": st.error}
                for st in self.current_plan.subtasks
            ],
            total_steps=total_steps,
            duration_seconds=duration
        )
    
    def decompose(self, goal: str, max_subtasks: int = 10) -> ExecutionPlan:
        """
        Use LLM to decompose a high-level goal into executable subtasks.
        """
        prompt = f"""You are a task planner. Decompose this goal into atomic subtasks.

GOAL: {goal}

Output a JSON array of subtasks. Each subtask must have:
- id: unique string (e.g., "task_1", "task_2")
- description: clear action description
- domain: one of ["file", "system", "web", "gui", "report"]
- dependencies: array of subtask IDs that must complete first (empty if none)
- priority: 1-10 (1=most urgent)

RULES:
- Keep subtasks atomic (one action each)
- Maximum {max_subtasks} subtasks
- Order by logical sequence
- Use dependencies for order constraints

Example output:
[
  {{"id": "task_1", "description": "Create folder _Installers in Downloads", "domain": "file", "dependencies": [], "priority": 1}},
  {{"id": "task_2", "description": "Move .exe files to _Installers", "domain": "file", "dependencies": ["task_1"], "priority": 2}}
]

Output ONLY the JSON array, nothing else:"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=2000
        )
        
        raw = response.choices[0].message.content.strip()
        
        # Parse JSON
        try:
            # Handle markdown code blocks
            if "```" in raw:
                import re
                match = re.search(r'```(?:json)?\s*(.*?)```', raw, re.DOTALL)
                if match:
                    raw = match.group(1).strip()
            
            subtasks_data = json.loads(raw)
            
            subtasks = []
            for st in subtasks_data[:max_subtasks]:
                subtasks.append(Subtask(
                    id=st["id"],
                    description=st["description"],
                    domain=SubtaskDomain(st.get("domain", "file")),
                    dependencies=st.get("dependencies", []),
                    priority=st.get("priority", 5)
                ))
                
        except (json.JSONDecodeError, KeyError) as e:
            print(f"   ⚠️ Failed to parse subtasks: {e}")
            # Create a single fallback subtask
            subtasks = [Subtask(
                id="fallback_1",
                description=goal,
                domain=SubtaskDomain.GUI,
                priority=1
            )]
        
        return ExecutionPlan(goal=goal, subtasks=subtasks)
    
    def _execute_subtask(self, subtask: Subtask) -> Dict[str, Any]:
        """
        Execute a subtask using GAIAAgent.
        """
        try:
            agent = get_gaia_agent()
            result = agent.run(goal=subtask.description, timeout_seconds=60)
            return {
                "success": result.get("success", False),
                "output": result.get("final_answer", "No output"),
                "steps": result.get("steps_taken", 0)
            }
        except Exception as e:
            return {
                "success": False,
                "output": None,
                "error": str(e)
            }
    
    def _get_critic_feedback(self, subtask: Subtask, result: Dict[str, Any]) -> CriticFeedback:
        """
        Use LLM to evaluate if subtask was completed successfully.
        """
        prompt = f"""Evaluate if this subtask was completed successfully.

SUBTASK: {subtask.description}
RESULT: {json.dumps(result, indent=2)}

Respond with JSON:
{{
  "success": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "why you think it succeeded/failed",
  "should_retry": true/false (only if failed and retryable)
}}

JSON only:"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=500
            )
            
            raw = response.choices[0].message.content.strip()
            if "```" in raw:
                import re
                match = re.search(r'```(?:json)?\s*(.*?)```', raw, re.DOTALL)
                if match:
                    raw = match.group(1).strip()
            
            data = json.loads(raw)
            return CriticFeedback(
                subtask_id=subtask.id,
                success=data.get("success", False),
                confidence=data.get("confidence", 0.5),
                reasoning=data.get("reasoning", "Unknown"),
                should_retry=data.get("should_retry", False)
            )
        except Exception as e:
            # Default to trusting the execution result
            return CriticFeedback(
                subtask_id=subtask.id,
                success=result.get("success", False),
                confidence=0.5,
                reasoning=f"Critic evaluation failed: {e}",
                should_retry=not result.get("success", False)
            )
    
    def _generate_summary(self) -> str:
        """Generate a human-readable summary of the execution."""
        if self.current_plan is None:
            return "No plan executed"
        
        progress = self.current_plan.get_progress()
        completed = [st for st in self.current_plan.subtasks if st.status == SubtaskStatus.COMPLETED]
        failed = [st for st in self.current_plan.subtasks if st.status == SubtaskStatus.FAILED]
        
        summary = f"Completed {progress['completed']}/{progress['total']} subtasks.\n"
        
        if completed:
            summary += "\n✅ Completed:\n"
            for st in completed:
                summary += f"  - {st.description[:50]}\n"
        
        if failed:
            summary += "\n❌ Failed:\n"
            for st in failed:
                summary += f"  - {st.description[:50]} ({st.error or 'Unknown error'})\n"
        
        return summary


# For Windows GUI control via pyautogui
class WindowsActionTranslator:
    """
    Translates high-level actions to Windows-specific pyautogui commands.
    """
    
    @staticmethod
    def translate_to_pyautogui(action: Dict[str, Any]) -> str:
        """
        Convert an AI-OS action to a pyautogui command string.
        """
        action_type = action.get("action_type", "")
        params = action.get("params", {})
        
        if action_type == "mouse_click":
            x, y = params.get("x", 0), params.get("y", 0)
            return f"pyautogui.click({x}, {y})"
        
        elif action_type == "keyboard_type":
            text = params.get("text", "").replace("'", "\\'")
            return f"pyautogui.write('{text}')"
        
        elif action_type == "hotkey":
            keys = params.get("keys", [])
            args = ", ".join(f"'{k}'" for k in keys)
            return f"pyautogui.hotkey({args})"
        
        elif action_type == "screenshot":
            return "pyautogui.screenshot()"
        
        elif action_type == "wait":
            duration = params.get("duration", 1)
            return f"pyautogui.sleep({duration})"
        
        else:
            # Default: do nothing harmful
            return "pyautogui.sleep(0.5)"


if __name__ == "__main__":
    # Test the planner
    planner = CentralPlanner()
    
    test_goal = """
    1. Create a folder called 'test_folder' on the Desktop
    2. Create a text file inside it called 'hello.txt' with content 'Hello World'
    """
    
    result = planner.run(test_goal)
    print("\n" + "=" * 60)
    print("PLAN RESULT:")
    print(f"Success: {result.success}")
    print(f"Summary: {result.summary}")
    print(f"Duration: {result.duration_seconds:.2f}s")
