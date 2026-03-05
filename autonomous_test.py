#!/usr/bin/env python3
"""
TRUE AUTONOMOUS AGENT LOOP

This is the real test - give the model a goal and let it:
1. Plan its own steps
2. Choose its own actions
3. Execute autonomously
4. Verify completion

NO HAND-HOLDING. The model must figure it out.
"""
import os
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(current_dir, '.env'))

from models.two_stream_caller import TwoStreamModelCaller
from execution.action_router import ActionRouter
from control.logging_config import log_thinking, log_execution, get_thinking_log_path
from memory.skill_library import SkillLibrary

# Initialize
caller = TwoStreamModelCaller('llama-3.1-8b-instant', 'executor')
router = ActionRouter()
skills = SkillLibrary()

MAX_STEPS = 10  # Safety limit


def run_autonomous_agent(goal: str):
    """
    Hierarchical autonomous agent loop.
    Supports sub-goals and task partitioning.
    """
    print("=" * 70)
    print("HIERARCHICAL AUTONOMOUS AGENT")
    print("=" * 70)
    print(f"\nGOAL: {goal}")
    print(f"\nThinking log: {get_thinking_log_path()}")
    print("=" * 70)
    
    # Hierarchical State
    sub_goals = [] # List of {goal: str, status: str, result: str}
    execution_history = []
    
    base_prompt = f"""You are a hierarchical autonomous OS agent. Your top-level goal is:
{goal}

You have these action types available:
- command_run: Execute terminal commands (use for apt, systemctl, sudo, etc)
- file_write: Write content to a file (path, content, append)
- file_read: Read a file
- file_edit: Find/replace in a file
- dir_create: Create a directory
- screenshot: Take a screenshot
- wait: Use action_type "wait" with reason "GOAL_COMPLETE" when finished, or use it to PAUSE for sub-task results.

NEW CAPABILITY: SUB-GOALS
You can define sub-goals to break down complex tasks. 
To add a sub-goal, include "SUBGOAL: <description>" in your thinking.
The system will track these sub-goals for you.

RULES:
1. Execute ONE action at a time.
2. If the task is complex, DEFINE sub-goals first.
3. Update the status of sub-goals as you progress.
4. When all sub-goals and the main goal are COMPLETE, output action_type "wait" with reason "GOAL_COMPLETE".

Think step by step. What's the plan?"""

    # Check for relevant skills
    existing_skills = skills.find_relevant_skill(goal)
    skills_text = ""
    if existing_skills:
        skills_text = "\n\nRELEVANT SKILLS FOUND IN MEMORY:\n"
        for i, s in enumerate(existing_skills):
            skills_text += f"- Skill {i+1}: {s['name']} (App: {s['app']})\n"

    for step_num in range(1, MAX_STEPS + 1):
        print(f"\n[Step {step_num}] Agent thinking...")
        
        # Build hierarchy context
        hierarchy_text = ""
        if sub_goals:
            hierarchy_text = "\n\nCURRENT SUB-GOALS:\n"
            for i, sg in enumerate(sub_goals):
                hierarchy_text += f"{i+1}. [{sg['status']}] {sg['goal']}\n"
        
        history_text = ""
        if execution_history:
            history_text = "\n\nRECENT EXECUTION HISTORY:\n"
            for h in execution_history[-5:]: # Only show last 5 for context efficiency
                history_text += f"- {h['action']}: {h['result']}\n"
        
        full_context = base_prompt + skills_text + hierarchy_text + history_text + "\n\nWhat is your NEXT action or sub-goal update?"
        
        try:
            result = caller.call(full_context, "Decide your next action. Use thinking to manage sub-goals.")
        except Exception as e:
            print(f"   Model error: {e}")
            break
        
        # Extract sub-goals from thinking
        import re
        new_sg_matches = re.findall(r"SUBGOAL:\s*(.*)", result.thinking)
        for sg_body in new_sg_matches:
            if not any(sg['goal'] == sg_body.strip() for sg in sub_goals):
                sub_goals.append({"goal": sg_body.strip(), "status": "PENDING", "result": ""})
                print(f"   + New sub-goal added: {sg_body.strip()}")

        action_type = result.action.action_type.value
        log_thinking(f"Step {step_num}", result.thinking, result.action.model_dump())
        
        if action_type == "wait" and "COMPLETE" in result.action.reason.upper():
            print(f"\n✓ Agent reports: MAIN GOAL COMPLETE")
            break
        
        print(f"   Action: {action_type} ({result.action.params})")
        exec_result = router.route(result.action)
        log_execution(action_type, exec_result)
        
        # Safe result extraction
        if exec_result is None:
            status, output, error = "error", "", "Router returned None"
        else:
            status = exec_result.get("status", "unknown")
            output = (exec_result.get("output") or "")[:200]
            error = exec_result.get("error") or ""
        
        res_str = f"{status}: {output or error}"
        execution_history.append({"action": f"{action_type}({result.action.params})", "result": res_str})
        
        # Update sub-goal status based on thinking/result (simple heuristic for now)
        if status == "success" and sub_goals:
            # We can improve this with a second LLM pass or smarter regex
            pass

        if status == "success":
            print(f"   ✓ Success")
        else:
            print(f"   ✗ Failed: {error or output}")

    # After completion, store the sequence if successful
    if execution_history and all(h['result'].startswith('success') for h in execution_history):
         print(f"\n[MEMORY] Storing successful sequence as a new skill...")
         skills.store_success_sequence(goal, execution_history)

    return execution_history


if __name__ == "__main__":
    # THE REAL TEST - just the goal, no hand-holding
    goal = """Install Nginx web server. Configure it to serve a custom HTML page 
at localhost that says "Agent Benchmark Passed". Make sure the firewall (UFW) 
allows traffic on port 80. Verify the server is working by fetching the page."""
    
    run_autonomous_agent(goal)
    
    # Final manual verification
    print("\n" + "=" * 70)
    print("MANUAL VERIFICATION")
    print("=" * 70)
    print("\nNginx status:")
    os.system("sudo systemctl is-active nginx 2>/dev/null || echo 'not running'")
    print("\ncurl result:")
    os.system("curl -s http://localhost 2>/dev/null | head -5 || echo 'failed'")
