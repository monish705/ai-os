"""
Test script for two-stream architecture

Run a single goal to verify the architecture works.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator.minimal_test import MinimalOrchestrator

if __name__ == "__main__":
    print("="*60)
    print("TWO-STREAM ARCHITECTURE TEST")
    print("="*60)
    
    orchestrator = MinimalOrchestrator()
    
    # Test goal
    goal = "Create a directory called test_dir using mkdir -p"
    
    print(f"\nTest Goal: {goal}\n")
    
    result = orchestrator.run_goal(goal)
    
    print("\n" + "="*60)
    print(f"FINAL RESULT: {result['status']}")
    print("="*60)
