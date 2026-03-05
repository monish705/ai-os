"""
Autonomous Loop with Two-Stream Architecture

Replaces the old autonomous loop with proper action validation.
"""
import json
import time
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator.main_v2 import Orchestrator


class AutonomousLoop:
    def __init__(self):
        self.orchestrator = Orchestrator()
        self.goal_file = Path("workspace/goals.json")
        self.loop_sleep = int(os.getenv("AUTONOMOUS_LOOP_SLEEP", "10"))
        self.max_retries = 3
        self.running = True
        
    def run(self):
        """Main autonomous loop"""
        print("[INFO] Autonomous loop started")
        print(f"[INFO] Loop sleep interval: {self.loop_sleep}s")
        print(f"[INFO] Max retries per goal: {self.max_retries}")
        
        while self.running:
            try:
                # Load goals
                goals = self._load_goals()
                
                if goals["pending"]:
                    # Process next goal
                    goal_entry = goals["pending"][0]
                    goal = goal_entry["goal"]
                    retry_count = goal_entry.get("retry_count", 0)
                    
                    print(f"\n[INFO] Processing goal: {goal} (attempt {retry_count + 1})")
                    
                    # Execute goal
                    result = self.orchestrator.run_goal(goal)
                    
                    # Update goals file
                    if result.get("completed"):
                        print(f"[SUCCESS] Goal completed!")
                        goals["pending"].pop(0)
                        goals["completed"].append({
                            "goal": goal,
                            "result": "success",
                            "timestamp": time.time()
                        })
                    else:
                        # Failed - check retry count
                        if retry_count < self.max_retries:
                            print(f"[RETRY] Goal failed, will retry (attempt {retry_count + 2}/{self.max_retries})")
                            goals["pending"][0]["retry_count"] = retry_count + 1
                        else:
                            print(f"[FAILED] Goal failed after {self.max_retries} attempts")
                            goals["pending"].pop(0)
                            goals["completed"].append({
                                "goal": goal,
                                "result": "failed",
                                "error": result.get("error", "Unknown error"),
                                "timestamp": time.time()
                            })
                    
                    self._save_goals(goals)
                    
                    # Sleep after processing
                    time.sleep(self.loop_sleep)
                else:
                    # No goals - sleep
                    print("[INFO] No pending goals, sleeping...")
                    time.sleep(self.loop_sleep)
                    
            except KeyboardInterrupt:
                print("\n[INFO] Shutting down gracefully...")
                self.running = False
            except Exception as e:
                print(f"[ERROR] Loop crashed: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(self.loop_sleep)
    
    def _load_goals(self):
        """Load goals from file"""
        if not self.goal_file.exists():
            return {"pending": [], "completed": []}
        
        with open(self.goal_file, 'r') as f:
            return json.load(f)
    
    def _save_goals(self, goals):
        """Save goals to file"""
        with open(self.goal_file, 'w') as f:
            json.dump(goals, f, indent=2)


if __name__ == "__main__":
    loop = AutonomousLoop()
    loop.run()
