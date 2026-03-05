"""
Critic Model - Sandboxed, Independent, Reports Only

SANDBOX RULES:
1. Receives action + result + goal (READ ONLY)
2. Can run read-only verification commands
3. CANNOT modify state
4. CANNOT call the agent
5. Sends back ONE structured report
6. NO bidirectional conversation. EVER.

The Critic is a completely separate process.
It observes what happened, runs its own checks, and sends back a report.
That's it.
"""
import subprocess
import json
import os
from typing import Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from dotenv import load_dotenv

# Import locally to avoid circular dependencies
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from security.policy_engine import PolicyEngine

load_dotenv()


@dataclass
class VerificationReport:
    """Structured verification report from Critic"""
    
    # Core verification
    verified: bool
    confidence: float  # 0.0 to 1.0
    
    # Details
    goal_progress: str  # "none", "partial", "complete"
    issues: list
    warnings: list
    
    # Verification evidence
    verification_commands: list
    verification_results: list
    
    # Rollback decision (NEW - CRITICAL FIX)
    should_rollback: bool  # Tells main loop whether to rollback
    
    # Summary
    summary: str
    timestamp: str
    
    def to_dict(self) -> dict:
        return asdict(self)


class CriticModel:
    """
    Completely isolated verification process.
    
    ISOLATION GUARANTEES:
    - Separate model instance (does NOT share with agent)
    - Cannot send messages to agent
    - Cannot modify system state
    - Can only run read-only verification commands
    - Returns ONE report, then done
    """
    
    def __init__(self, model: str = "llama-3.3-70b-versatile"):
        """
        Initialize Critic with its own model instance.
        
        Args:
            model: Model to use for verification analysis (upgraded to 70B for System 2 reasoning)
        """
        self.model_name = model
        self._init_client()
    
    def _init_client(self):
        """Initialize Groq client for critic"""
        try:
            from groq import Groq
            self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        except ImportError:
            print("[CRITIC] Warning: groq not installed, using mock mode")
            self.client = None
    
    def verify(
        self,
        goal: str,
        action: Dict[str, Any],
        result: Dict[str, Any],
        context: Optional[str] = None
    ) -> VerificationReport:
        """
        Verify if an action achieved its intended purpose.
        
        3-STEP VERIFICATION FLOW (CRITICAL FIX):
        1. PLAN: LLM decides what to verify
        2. RUN: Execute verification commands, CAPTURE output
        3. JUDGE: LLM judges based on ACTUAL output
        
        Args:
            goal: Original user goal
            action: The action that was executed (read-only)
            result: The result of execution (read-only)
            context: Optional additional context
            
        Returns:
            VerificationReport: Structured verification report
        """
        # === STEP 1: PLAN ===
        plan_prompt = self._build_verification_prompt(goal, action, result, context)
        plan_analysis = self._get_ai_analysis(plan_prompt)
        parsed_plan = self._parse_analysis(plan_analysis)
        
        # === STEP 2: RUN (and CAPTURE output) ===
        verification_results = self._run_verifications(parsed_plan.get("verification_commands", []))
        
        # === STEP 3: JUDGE (based on ACTUAL output) ===
        judge_prompt = f"""You are a CRITIC judging verification results.

GOAL: {goal}
ACTION: {json.dumps(action, indent=2)}
RESULT: {json.dumps(result, indent=2)}

VERIFICATION OUTPUT:
{json.dumps(verification_results, indent=2)}

Based on the ACTUAL verification output, did it work?

Output JSON:
{{
    "verified": true/false,
    "confidence": 0.0-1.0,
    "goal_progress": "none"/"partial"/"complete",
    "issues": ["list of problems found"],
    "should_rollback": true/false,
    "summary": "one sentence"
}}

should_rollback should be true if the action clearly failed or broke something."""
        
        judge_analysis = self._get_ai_analysis(judge_prompt)
        final_judgment = self._parse_analysis(judge_analysis)
        
        # Build final report with judgment
        report = VerificationReport(
            verified=final_judgment.get("verified", False),
            confidence=final_judgment.get("confidence", 0.0),
            goal_progress=final_judgment.get("goal_progress", "unknown"),
            issues=final_judgment.get("issues", []),
            warnings=parsed_plan.get("warnings", []),
            verification_commands=parsed_plan.get("verification_commands", []),
            verification_results=verification_results,
            should_rollback=final_judgment.get("should_rollback", False),  # NEW
            summary=final_judgment.get("summary", "Verification complete"),
            timestamp=datetime.now().isoformat()
        )
        
        return report
    
    def _build_verification_prompt(
        self,
        goal: str,
        action: Dict[str, Any],
        result: Dict[str, Any],
        context: Optional[str]
    ) -> str:
        """Build the verification prompt for the AI"""
        
        # Detect OS for appropriate commands
        import platform
        is_windows = platform.system() == "Windows"
        
        if is_windows:
            read_only_examples = "type, dir, findstr, powershell Get-Content"
            file_check_example = 'type "C:\\path\\to\\file.txt"'
        else:
            read_only_examples = "cat, ls, grep, head, tail, stat"
            file_check_example = "cat /path/to/file.txt"
        
        prompt = f"""You are a CRITIC. Your ONLY job is to verify if work was done correctly.

You are ISOLATED. You cannot:
- Talk to the agent
- Modify anything
- Execute non-read-only commands
- Do anything except verify and report

ORIGINAL GOAL:
{goal}

ACTION TAKEN:
{json.dumps(action, indent=2)}

RESULT:
{json.dumps(result, indent=2)}

{f"CONTEXT: {context}" if context else ""}

OPERATING SYSTEM: {"Windows" if is_windows else "Linux/Unix"}

VERIFICATION TASKS:
1. Did the action contribute to the goal?
2. Was it executed correctly (check status)?
3. Are there any errors in the result?
4. What evidence would prove success?

OUTPUT FORMAT (JSON only, no markdown):
{{
    "verified": true or false,
    "confidence": 0.0 to 1.0,
    "goal_progress": "none" | "partial" | "complete",
    "issues": ["list", "of", "issues", "found"],
    "warnings": ["list", "of", "warnings"],
    "verification_commands": ["read-only commands to verify"],
    "summary": "One sentence summary of verification"
}}

IMPORTANT: 
- verification_commands must be READ-ONLY: {read_only_examples}
- Example file check: {file_check_example}
- Do NOT suggest commands that modify state
- Be conservative with confidence scores

OUTPUT JSON:"""
        
        return prompt
    
    def _get_ai_analysis(self, prompt: str) -> str:
        """Get AI analysis from the model"""
        if not self.client:
            # Mock response for testing
            return json.dumps({
                "verified": True,
                "confidence": 0.8,
                "goal_progress": "partial",
                "issues": [],
                "warnings": ["Mock mode - no real verification"],
                "verification_commands": [],
                "summary": "Mock verification complete"
            })
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # Low temperature for consistent analysis
                max_tokens=500
            )
            return response.choices[0].message.content
        except Exception as e:
            return json.dumps({
                "verified": False,
                "confidence": 0.0,
                "goal_progress": "unknown",
                "issues": [f"AI analysis failed: {str(e)}"],
                "warnings": [],
                "verification_commands": [],
                "summary": "Verification failed due to AI error"
            })
    
    def _parse_analysis(self, analysis: str) -> dict:
        """Parse AI analysis into structured format"""
        try:
            # Try to extract JSON from response
            # Handle potential markdown code blocks
            if "```json" in analysis:
                start = analysis.find("```json") + 7
                end = analysis.find("```", start)
                analysis = analysis[start:end]
            elif "```" in analysis:
                start = analysis.find("```") + 3
                end = analysis.find("```", start)
                analysis = analysis[start:end]
            
            return json.loads(analysis.strip())
        except json.JSONDecodeError:
            # Fallback: try to find JSON object in text
            import re
            match = re.search(r'\{[^{}]*\}', analysis, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except:
                    pass
            
            return {
                "verified": False,
                "confidence": 0.0,
                "goal_progress": "unknown",
                "issues": ["Could not parse AI response"],
                "warnings": [analysis[:200]],
                "verification_commands": [],
                "summary": "Parse error"
            }
    
    def _run_verifications(self, commands: list) -> list:
        """
        Run read-only verification commands.
        
        ISOLATION: Only read-only commands are allowed.
        PolicyEngine.is_read_only() enforces this.
        """
        results = []
        
        for cmd in commands[:5]:  # Limit to 5 commands
            if not cmd or not isinstance(cmd, str):
                continue
            
            # CRITICAL: Only run read-only commands
            if not PolicyEngine.is_read_only(cmd):
                results.append({
                    "command": cmd,
                    "status": "blocked",
                    "output": "Blocked: Not a read-only command"
                })
                continue
            
            try:
                # Run with timeout and capture output
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=10  # 10 second timeout
                )
                results.append({
                    "command": cmd,
                    "status": "success" if proc.returncode == 0 else "failed",
                    "output": proc.stdout[:500] if proc.stdout else "",
                    "error": proc.stderr[:200] if proc.stderr else ""
                })
            except subprocess.TimeoutExpired:
                results.append({
                    "command": cmd,
                    "status": "timeout",
                    "output": "Command timed out after 10s"
                })
            except Exception as e:
                results.append({
                    "command": cmd,
                    "status": "error",
                    "output": str(e)
                })
        
        return results


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def verify_action(goal: str, action: dict, result: dict) -> VerificationReport:
    """Convenience function for verification"""
    critic = CriticModel()
    return critic.verify(goal, action, result)


# ============================================================================
# TEST
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("CRITIC MODEL TEST")
    print("=" * 60)
    
    critic = CriticModel()
    
    # Test case: Nginx installation
    goal = "Install Nginx web server"
    action = {
        "action_type": "command_run",
        "params": {"command": "sudo apt install nginx -y"}
    }
    result = {
        "status": "success",
        "output": "nginx is already the newest version (1.18.0-6ubuntu14.4)."
    }
    
    report = critic.verify(goal, action, result)
    
    print(f"\nGoal: {goal}")
    print(f"Action: {action['action_type']}")
    print(f"Result Status: {result['status']}")
    print("\n--- CRITIC REPORT ---")
    print(f"Verified: {report.verified}")
    print(f"Confidence: {report.confidence}")
    print(f"Progress: {report.goal_progress}")
    print(f"Issues: {report.issues}")
    print(f"Summary: {report.summary}")
    
    if report.verification_results:
        print("\nVerification Commands Run:")
        for vr in report.verification_results:
            print(f"  {vr['command']}: {vr['status']}")
