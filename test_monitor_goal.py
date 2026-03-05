"""
Test script for Full Goal on Lite Orchestrator

Runs the "System Monitoring Service" goal using the two-stream architecture
but WITHOUT the memory system overhead.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator.main_lite import LiteOrchestrator

if __name__ == "__main__":
    print("="*60)
    print("TESTING ARCHITECTURE ON FULL GOAL (NO MEMORY)")
    print("="*60)
    
    orchestrator = LiteOrchestrator()
    
    # The actual complex goal
    goal = """Create a robust system monitoring service. 
    1) Create a directory sys_mon. 
    2) Inside it, create a virtual environment and install flask and psutil. 
    3) Create a monitor.py that logs CPU/Memory to a JSON file every 5 seconds. 
    4) Create a systemd service file to run this. 
    5) Verify it works."""
    
    print(f"\nGOAL: {goal}\n")
    print("-" * 60)
    
    result = orchestrator.run_goal(goal)
    
    print("\n" + "="*60)
    print(f"FINAL RESULT: {'SUCCESS' if not result['failed'] else 'FAILED'}")
    print(f"Completed Steps: {len(result['completed'])}")
    print(f"Failed Steps: {len(result['failed'])}")
    print("="*60)
