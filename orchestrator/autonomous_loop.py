"""Layer 7 - Autonomous Loop: Long-running daemon with configurable rate limiting"""
import time
import json
import logging
import signal
import os
import sys
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator.main import Orchestrator
from memory.manager import MemoryManager

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger("autonomous_loop")


class AutonomousLoop:
    def __init__(self):
        self.orchestrator = Orchestrator()
        self.memory = MemoryManager()
        self.goal_queue = []  # Goals waiting to be executed
        self.running = True
        
        # Configurable sleep interval (CRITICAL for rate limiting)
        self.loop_sleep = int(os.getenv("AUTONOMOUS_LOOP_SLEEP", 10))
        
        # Maximum retry attempts per goal
        self.max_retries = 3
        
        # Memory consolidation interval
        self.consolidate_interval = 3600  # Consolidate memory every hour
        self.last_consolidation = time.time()
        
        # Graceful shutdown on SIGTERM
        signal.signal(signal.SIGTERM, self._handle_shutdown)

    def add_goal(self, goal: str, priority: int = 5, retry_count: int = 0):
        """
        Add goal to queue with priority and retry tracking
        
        Args:
            goal: Goal description
            priority: Priority level (lower = higher priority)
            retry_count: Number of times this goal has been retried
        """
        self.goal_queue.append({
            "goal": goal,
            "priority": priority,
            "retry_count": retry_count,
            "added_at": time.time()
        })
        
        # Lower number = higher priority
        self.goal_queue.sort(key=lambda x: x["priority"])
        
        logger.info(
            f"Goal added: {goal} (priority {priority}, retry {retry_count}/{self.max_retries}). "
            f"Queue size: {len(self.goal_queue)}"
        )

    def run(self):
        """Main loop — runs forever until shutdown"""
        logger.info("Autonomous loop started")
        logger.info(f"Loop sleep interval: {self.loop_sleep}s (configurable via AUTONOMOUS_LOOP_SLEEP)")
        logger.info(f"Max retries per goal: {self.max_retries}")
        
        while self.running:
            # === Check for new goals (from user, scheduler, or other sources) ===
            self._check_for_new_goals()

            # === Execute next goal if available ===
            if self.goal_queue:
                current = self.goal_queue.pop(0)
                logger.info(f"Starting goal: {current['goal']} (attempt {current['retry_count'] + 1})")

                try:
                    result = self.orchestrator.run_goal(current["goal"])
                    logger.info(
                        f"Goal completed: {len(result['completed'])} steps done, "
                        f"{len(result['failed'])} failed"
                    )

                    # If critical steps failed, maybe replan and retry
                    if result["failed"] and self._is_recoverable(result):
                        retry_count = current.get("retry_count", 0)
                        
                        if retry_count < self.max_retries:
                            logger.info(f"Attempting recovery... (retry {retry_count + 1}/{self.max_retries})")
                            # Re-add with high priority and incremented retry count
                            self.add_goal(
                                current["goal"], 
                                priority=1, 
                                retry_count=retry_count + 1
                            )
                        else:
                            logger.error(
                                f"Goal failed after {self.max_retries} retries. Giving up: {current['goal']}"
                            )
                            self.memory.store_failure(
                                current["goal"], 
                                {"retry_count": retry_count}, 
                                {"error": "Max retries exceeded"}
                            )

                except Exception as e:
                    logger.error(f"Goal crashed: {e}")
                    # Don't crash the loop — log and move on
                    self.memory.store_failure(current["goal"], {}, {"error": str(e)})
                
                # === CRITICAL: Mandatory sleep after EVERY goal execution ===
                # This prevents rate limit bypass when multiple goals are queued
                logger.debug(f"Sleeping {self.loop_sleep}s to respect rate limits...")
                time.sleep(self.loop_sleep)
            
            else:
                # Nothing to do — sleep briefly
                logger.debug("No goals in queue. Waiting...")
                time.sleep(self.loop_sleep)

            # === Periodic memory consolidation ===
            if time.time() - self.last_consolidation > self.consolidate_interval:
                logger.info("Consolidating memory...")
                self.memory.consolidate()
                self.last_consolidation = time.time()

    def _check_for_new_goals(self):
        """
        Check multiple sources for new goals:
        1. A goals file that the user can write to
        2. A REST API endpoint (future)
        3. A scheduled task list (cron-like) (future)
        4. Watching for specific file/event triggers (future)
        """
        try:
            goals_file = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "workspace",
                "goals.json"
            )
            
            with open(goals_file, "r") as f:
                goals = json.load(f)
            
            for g in goals.get("pending", []):
                # Only add if not already in queue (prevent duplicates)
                if not any(q["goal"] == g["goal"] for q in self.goal_queue):
                    self.add_goal(g["goal"], g.get("priority", 5), retry_count=0)
            
            # Clear pending after reading
            goals["pending"] = []
            
            with open(goals_file, "w") as f:
                json.dump(goals, f, indent=2)
        
        except FileNotFoundError:
            pass  # File doesn't exist yet, that's fine
        except Exception as e:
            logger.error(f"Error checking goals file: {e}")

    def _is_recoverable(self, result) -> bool:
        """Check if failures are recoverable (not permanent blocks)"""
        for step in result["failed"]:
            if step.get("reason") == "user_denied":
                return False  # User said no — don't retry
            if step.get("reason") == "blocked":
                return False  # Policy blocked — don't retry
        return True

    def _handle_shutdown(self, signum, frame):
        """Graceful shutdown handler"""
        logger.info("Shutting down gracefully...")
        self.running = False
        
        # Save current state so it can resume
        state_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "workspace",
            "loop_state.json"
        )
        
        with open(state_file, "w") as f:
            json.dump({"queue": self.goal_queue}, f, indent=2)


# Entry point
if __name__ == "__main__":
    loop = AutonomousLoop()
    
    # Restore any saved state from before shutdown
    try:
        state_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "workspace",
            "loop_state.json"
        )
        
        with open(state_file) as f:
            state = json.load(f)
            loop.goal_queue = state.get("queue", [])
        
        logger.info(f"Restored {len(loop.goal_queue)} goals from previous session")
    
    except FileNotFoundError:
        pass
    
    loop.run()
