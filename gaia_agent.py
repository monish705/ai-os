"""
GAIA-Ready Autonomous Agent v2

ARCHITECTURE:
┌─────────────────────────────────────────────────────────────────────────┐
│                      TWO STREAM MODEL CALLER                            │
│                                                                         │
│  <thinking>                          <action>                           │
│  I need to install Nginx...         {"action_type": "command_run",     │
│  First check if apt works...         "params": {"command": "..."}}      │
│  </thinking>                         </action>                          │
│         │                                  │                            │
│         ▼                                  ▼                            │
│  Logged to FILE only               Policy Check → Execute → Critic     │
│  (Never in terminal)               (Shown in terminal)                  │
└─────────────────────────────────────────────────────────────────────────┘

KEY CHANGES FROM V1:
- No predefined commands - model generates ANY action
- Policy Engine blocklist-only - blocks ~30 dangerous patterns
- Everything else ALLOWED (unrestricted capability)
- Memory integration (store/recall)
- Critic verification (optional)
- Browser/Vision automation
"""
import os
import sys
import json
import time
from datetime import datetime
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

load_dotenv()

from models.two_stream_caller import TwoStreamModelCaller
from execution.action_router import ActionRouterV3

# Use mem0-based memory (with fallback to SQLite)
try:
    from memory.mem0_manager import MemoryManager
    print("[INIT] Using mem0 memory system")
except ImportError:
    from memory.manager import MemoryManager
    print("[INIT] Using SQLite memory system (fallback)")

from security.policy_engine import PolicyEngine

# Optional imports
try:
    from critic.critic_model import CriticModel
    CRITIC_AVAILABLE = True
except ImportError:
    CRITIC_AVAILABLE = False

try:
    from control.snapshot_manager import SnapshotManager
    SNAPSHOT_AVAILABLE = True
except ImportError:
    SNAPSHOT_AVAILABLE = False


class GAIAAgent:
    """
    GAIA Benchmark Ready Autonomous Agent
    
    Features:
    - Two-stream architecture (thinking logged, action executed)
    - NO predefined commands - generates ANY action
    - Policy Engine (blocklist-only safety)
    - Memory system (stores learnings)
    - Critic verification (optional)
    - Browser + Vision automation
    """
    
    def __init__(
        self,
        enable_memory: bool = True,
        enable_critic: bool = False,
        enable_policy: bool = True,
        max_steps: int = 20,
        verbose: bool = True
    ):
        self.enable_memory = enable_memory
        self.enable_critic = enable_critic
        self.enable_policy = enable_policy
        self.max_steps = max_steps
        self.verbose = verbose
        
        # Initialize Groq client ONCE (not per iteration) - CRITICAL FIX
        from groq import Groq
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        
        # Initialize components
        self.model = TwoStreamModelCaller()
        self.router = ActionRouterV3(
            enable_policy=enable_policy,
            enable_critic=False,  # Critic handled in main loop, not router
            browser_headless=True
        )
        
        # Memory (optional)
        self.memory = None
        if enable_memory:
            try:
                self.memory = MemoryManager()
                print("[AGENT] Memory system initialized")
            except Exception as e:
                print(f"[AGENT] Memory unavailable: {e}")
        
        # Critic (optional) - CRITICAL FIX: Init here, not in router
        self.critic = None
        if enable_critic and CRITIC_AVAILABLE:
            self.critic = CriticModel()
            print("[AGENT] Critic model initialized")
        
        # Snapshot Manager - CRITICAL FIX: NEW
        self.snapshot_mgr = None
        if SNAPSHOT_AVAILABLE:
            self.snapshot_mgr = SnapshotManager()
            print("[AGENT] Snapshot manager initialized")
        
        # Execution history
        self.history = []
        
        print(f"[AGENT] GAIA Agent initialized")
        print(f"  Memory: {'✓' if self.memory else '✗'}")
        print(f"  Policy: {'✓' if enable_policy else '✗'}")
        print(f"  Critic: {'✓' if self.critic else '✗'}")
        print(f"  Snapshot: {'✓' if self.snapshot_mgr else '✗'}")
    
    def run(self, goal: str, timeout_seconds: int = 300) -> dict:
        """
        Run autonomous agent to achieve goal.
        
        Args:
            goal: Natural language goal (e.g., "Install Nginx and verify it's running")
            timeout_seconds: Maximum wall-clock time (default 300s = 5 min) - CRITICAL FIX
            
        Returns:
            Execution summary with all steps, results, and verification
        """
        print("\n" + "=" * 70)
        print(f"🎯 GOAL: {goal}")
        print("=" * 70 + "\n")
        
        # Pass goal to router for critic context
        self.router.goal = goal
        
        # Recall relevant memories
        context = self._get_memory_context(goal)
        
        step = 0
        completed = []
        failed = []
        start_time = time.time()  # CRITICAL FIX: Track wall-clock time
        
        while step < self.max_steps:
            # === TIMEOUT CHECK (CRITICAL FIX) ===
            elapsed = time.time() - start_time
            if elapsed > timeout_seconds:
                print(f"\n⏰ TIMEOUT after {elapsed:.1f}s (limit: {timeout_seconds}s)")
                break
            
            step += 1
            print(f"\n--- Step {step}/{self.max_steps} ---")
            
            # Build context from history
            history_context = self._build_history_context()
            
            # Build full context for model
            full_context = f"GOAL: {goal}\n\n{context}\n\n{history_context}" if context else f"GOAL: {goal}\n\n{history_context}"
            
            # Get AI response (thinking + action)
            response = self.model.call(
                context=full_context,
                step=f"Step {step}/{self.max_steps}: Determine next action to achieve goal"
            )
            
            # Check for completion or errors
            if response is None:
                print("[AGENT] Model returned None - stopping")
                break
            
            # ModelOutput is a Pydantic object with .thinking and .action attributes
            thinking = response.thinking if hasattr(response, 'thinking') else ""
            action = response.action if hasattr(response, 'action') else None
            
            # Convert action to dict immediately for consistent handling
            action_dict = None
            if action:
                action_dict = action.model_dump() if hasattr(action, 'model_dump') else (action.dict() if hasattr(action, 'dict') else action)
            
            # Log thinking (to file, not terminal)
            self._log_thinking(step, thinking)
            
            # Check if model indicates completion
            if self._is_goal_complete(thinking, action_dict):
                print("\n✅ GOAL COMPLETED")
                break
            
            # Validate action exists
            if not action_dict:
                print("[AGENT] No action returned - continuing")
                continue
            
            action_type = action_dict.get("action_type", "unknown")
            print(f"[ACTION] {action_type}")
            if self.verbose:
                params = action_dict.get("params", {})
                if "command" in params:
                    print(f"  Command: {params['command'][:100]}")
            
            # === SNAPSHOT BEFORE EXECUTION (CRITICAL FIX) ===
            snapshot_id = None
            if self.snapshot_mgr:
                if action_type in ["file_write", "file_edit", "file_delete"]:
                    filepath = params.get("path", "")
                    if filepath:
                        snapshot_id = self.snapshot_mgr.snapshot_file(filepath)
                elif action_type == "package_install":
                    snapshot_id = self.snapshot_mgr.snapshot_packages()
                elif action_type in ["service_start", "service_stop"]:
                    service = params.get("service", "")
                    if service:
                        snapshot_id = self.snapshot_mgr.snapshot_service(service)
            
            # === EXECUTE ACTION (through router with policy check) ===
            result = self.router.route_dict(action_dict)
            
            # Handle blocked actions
            if result.get("status") == "blocked":
                print(f"[BLOCKED] {result.get('error', 'Dangerous command blocked')}")
                failed.append({
                    "step": step,
                    "action": action_dict,
                    "blocked": True,
                    "reason": result.get("error")
                })
                continue
            
            # === CRITIC VERIFICATION (CRITICAL FIX) ===
            status = result.get("status", "unknown")
            should_rollback = False
            
            if self.critic and status == "success":
                report = self.critic.verify(goal, action_dict, result)
                print(f"  🔍 Critic: {'✓' if report.verified else '✗'} {report.summary}")
                
                # === ROLLBACK IF NEEDED (CRITICAL FIX) ===
                if report.should_rollback and snapshot_id and self.snapshot_mgr:
                    print(f"  ↩️ Rolling back {snapshot_id}")
                    self.snapshot_mgr.rollback(snapshot_id)
                    should_rollback = True
                    failed.append({
                        "step": step,
                        "action": action_dict,
                        "rolled_back": True,
                        "reason": report.summary
                    })
                    continue  # Skip to next iteration
                
                # === STORE TO MEMORY WITH VERDICT (CRITICAL FIX) ===
                if self.memory:
                    self.memory.store_action_result(
                        action_dict, 
                        report.verified, 
                        report.summary
                    )
            
            # Show result
            output = result.get("output", "")
            error = result.get("error")
            
            if status == "success" and not should_rollback:
                print(f"[SUCCESS] {output[:200] if output else 'Done'}")
                completed.append({
                    "step": step,
                    "action": action_dict,
                    "result": result
                })
            else:
                print(f"[FAILED] {error or 'Unknown error'}")
                failed.append({
                    "step": step,
                    "action": action_dict,
                    "error": error
                })
            
            # Store in history for context
            self.history.append({
                "step": step,
                "action": action_dict,
                "result": result
            })
        
        # Final summary
        summary = {
            "goal": goal,
            "total_steps": step,
            "completed": len(completed),
            "failed": len(failed),
            "completed_actions": completed,
            "failed_actions": failed,
            "success": len(failed) == 0 and len(completed) > 0
        }
        
        # Store completion in memory
        if self.memory:
            self.memory.store_completion(goal, completed, failed)
        
        print("\n" + "=" * 70)
        print(f"📊 SUMMARY: {len(completed)} completed, {len(failed)} failed")
        print("=" * 70)
        
        return summary
    
    def _get_memory_context(self, goal: str) -> str:
        """Recall relevant memories for context"""
        if not self.memory:
            return ""
        
        try:
            memories = self.memory.retrieve(goal, top_k=3)
            if not memories:
                return ""
            
            context_parts = ["RELEVANT PAST EXPERIENCE:"]
            for mem in memories:
                context_parts.append(f"- Goal: {mem.get('goal', 'unknown')}")
                context_parts.append(f"  Outcome: {mem.get('outcome', 'unknown')}")
            
            return "\n".join(context_parts)
        except Exception as e:
            print(f"[MEMORY] Recall error: {e}")
            return ""
    
    def _build_history_context(self) -> str:
        """Build context from execution history"""
        if not self.history:
            return "No actions taken yet."
        
        # Last 5 actions for context
        recent = self.history[-5:]
        parts = ["RECENT ACTIONS:"]
        
        for h in recent:
            action = h.get("action", {})
            result = h.get("result", {})
            parts.append(f"- Step {h['step']}: {action.get('action_type', 'unknown')}")
            parts.append(f"  Status: {result.get('status', 'unknown')}")
            if result.get("error"):
                parts.append(f"  Error: {result['error'][:100]}")
        
        return "\n".join(parts)
    
    def _log_thinking(self, step: int, thinking: str):
        """Log thinking to file only (not terminal)"""
        log_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"thinking_{datetime.now().strftime('%Y%m%d')}.log")
        
        with open(log_file, "a") as f:
            f.write(f"\n--- Step {step} @ {datetime.now().isoformat()} ---\n")
            f.write(thinking)
            f.write("\n")
    
    def _is_goal_complete(self, thinking: str, action: dict) -> bool:
        """Check if model indicates goal is complete"""
        # Check thinking for completion signals
        completion_signals = [
            "goal is complete",
            "task is done",
            "successfully completed",
            "all steps finished",
            "nothing more to do"
        ]
        thinking_lower = thinking.lower()
        if any(signal in thinking_lower for signal in completion_signals):
            return True
        
        # Check if action is a "done" type
        if action and action.get("action_type") == "done":
            return True
        
        return False
    
    def _store_memory(self, action: dict, result: dict, success: bool):
        """Store action/result in memory for future recall"""
        if not self.memory:
            return
        
        try:
            # Store as procedural memory if successful
            if success:
                step = {"action": action.get("action_type", "unknown")}
                self.memory.maybe_save_procedure(step, action, result)
        except Exception as e:
            print(f"[MEMORY] Store error: {e}")


# =============================================================================
# EXTENDED TWO STREAM CALLER - NO PREDEFINED COMMANDS
# =============================================================================

class TwoStreamModelCallerV2:
    """
    Extended Two-Stream Model Caller
    
    KEY CHANGE: No predefined action types!
    The model can generate ANY valid action, and the Policy Engine
    just blocks dangerous commands. Everything else is allowed.
    """
    
    def __init__(self):
        from groq import Groq
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = "llama-3.3-70b-versatile"
    
    def call(self, goal: str, context: str = "") -> dict:
        """
        Call LLM with two-stream prompt.
        
        Returns:
            {"thinking": str, "action": dict}
        """
        prompt = self._build_prompt(goal, context)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=2000
            )
            
            content = response.choices[0].message.content
            return self._parse_response(content)
            
        except Exception as e:
            print(f"[MODEL] Error: {e}")
            return None
    
    def _build_prompt(self, goal: str, context: str) -> str:
        """Build two-stream prompt with unrestricted capability"""
        
        return f"""You are an autonomous AI agent that can execute ANY action to achieve goals.
You have UNRESTRICTED CAPABILITY to run commands, manage files, browse the web, and more.

A safety system blocks only ~30 truly dangerous patterns (rm -rf /, format disk, etc.)
EVERYTHING ELSE is automatically allowed. You can:
- Install any software (apt, pip, npm, etc.)
- Create/edit/delete any files
- Run any terminal commands
- Browse any website
- Start/stop services
- Configure any settings
And much more...

GOAL: {goal}

{context}

OUTPUT TWO SECTIONS:

<thinking>
Your reasoning about what to do next. Consider:
- What the goal requires
- What you've already done (see context)
- What the next logical step is
- Any potential issues to handle

If the goal is already complete, say so here.
</thinking>

<action>
A JSON object with your next action. You can use ANY action_type:

TERMINAL:
{{"action_type": "command_run", "params": {{"command": "your command here"}}}}

FILE OPERATIONS:
{{"action_type": "file_write", "params": {{"path": "/path/to/file", "content": "..."}}}}
{{"action_type": "file_read", "params": {{"path": "/path/to/file"}}}}
{{"action_type": "file_edit", "params": {{"path": "/path", "find": "old", "replace": "new"}}}}
{{"action_type": "dir_create", "params": {{"path": "/path/to/dir"}}}}

BROWSER:
{{"action_type": "browser_navigate", "params": {{"url": "https://..."}}}}
{{"action_type": "browser_read", "params": {{}}}}
{{"action_type": "browser_click", "params": {{"selector": "button#submit"}}}}
{{"action_type": "browser_type", "params": {{"selector": "input#search", "text": "query"}}}}

SERVICES:
{{"action_type": "service_start", "params": {{"service": "nginx"}}}}
{{"action_type": "service_stop", "params": {{"service": "nginx"}}}}
{{"action_type": "package_install", "params": {{"package": "nginx", "manager": "apt"}}}}

CONTROL:
{{"action_type": "wait", "params": {{"seconds": 5}}}}
{{"action_type": "done", "params": {{}}}}  // Goal is complete

Include these required fields:
- action_type: string
- target: string (what this acts on)
- params: object (action parameters)
- confidence: float (0.0-1.0)
- reason: string (why this action)
</action>

Remember:
1. Think step by step in <thinking>
2. One action at a time in <action>
3. You CAN do anything not explicitly blocked
4. When done, use action_type: "done\""""
    
    def _parse_response(self, content: str) -> dict:
        """Parse two-stream response"""
        result = {"thinking": "", "action": None}
        
        # Extract thinking
        import re
        thinking_match = re.search(r"<thinking>(.*?)</thinking>", content, re.DOTALL)
        if thinking_match:
            result["thinking"] = thinking_match.group(1).strip()
        
        # Extract action
        action_match = re.search(r"<action>(.*?)</action>", content, re.DOTALL)
        if action_match:
            action_text = action_match.group(1).strip()
            # Find JSON in the action text
            json_match = re.search(r"\{.*\}", action_text, re.DOTALL)
            if json_match:
                try:
                    result["action"] = json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
        
        return result


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("🤖 GAIA-Ready Autonomous Agent v2")
    print("   Two-Stream Architecture | Unrestricted Capability | Blocklist Safety")
    print("=" * 70)
    
    # Example goal - can be anything!
    goal = "List the files in /tmp and create a test file called ai-os-test.txt"
    
    # Initialize agent
    agent = GAIAAgent(
        enable_memory=True,
        enable_critic=False,  # Enable for verification
        enable_policy=True,   # Blocklist-only safety
        max_steps=10,
        verbose=True
    )
    
    # Run
    result = agent.run(goal)
    
    print(f"\n🏁 Final Result: {'SUCCESS' if result['success'] else 'INCOMPLETE'}")
