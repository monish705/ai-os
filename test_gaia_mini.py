#!/usr/bin/env python3
"""
GAIA Mini-Benchmark - Viability Test
Run 2-5 questions from GAIA Level 1 to test the system before full benchmark.
"""
import os
import sys
import time
from datetime import datetime
from datasets import load_dataset

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gaia_agent import GAIAAgent


def run_gaia_mini_test(num_questions: int = 3):
    """
    Run a mini GAIA benchmark test.
    
    Args:
        num_questions: Number of questions to test (default: 3, max: 5)
    """
    print("=" * 80)
    print("🧪 GAIA MINI-BENCHMARK - VIABILITY TEST")
    print("=" * 80)
    print(f"Testing {num_questions} questions from GAIA Level 1 (easiest)")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80 + "\n")
    
    # Download GAIA dataset
    print("📥 Downloading GAIA Benchmark (Validation Set - Level 1)...")
    try:
        dataset = load_dataset("gaia-benchmark/GAIA", "2023_level1")["validation"]
        dataset = dataset.select(range(min(num_questions, len(dataset))))
        print(f"✅ Loaded {len(dataset)} questions\n")
    except Exception as e:
        print(f"❌ Failed to load dataset: {e}")
        print("Make sure you have: pip install datasets")
        return
    
    # Initialize agent with all safety features
    print("🤖 Initializing AI-OS Agent...")
    agent = GAIAAgent(
        enable_memory=True,
        enable_critic=True,  # CRITICAL: Enable critic for safety
        enable_policy=True,  # CRITICAL: Enable policy for security
        max_steps=15,        # Limit steps per question
        verbose=True
    )
    print("✅ Agent initialized with Critic + Policy + Memory\n")
    
    # Run benchmark
    results = []
    start_time = time.time()
    
    for idx, question_data in enumerate(dataset):
        print("\n" + "=" * 80)
        print(f"📝 QUESTION {idx + 1}/{len(dataset)}")
        print("=" * 80)
        
        question = question_data["Question"]
        expected_answer = question_data.get("Final answer", "N/A")
        
        print(f"Q: {question}")
        print(f"Expected Answer: {expected_answer}")
        print("-" * 80 + "\n")
        
        # Run agent
        question_start = time.time()
        try:
            result = agent.run(
                goal=question,
                timeout_seconds=180  # 3 minutes per question
            )
            
            # Extract final answer from result
            final_answer = result.get("final_answer", "No answer provided")
            success = result.get("success", False)
            
            question_time = time.time() - question_start
            
            # Store result
            results.append({
                "question_num": idx + 1,
                "question": question,
                "expected": expected_answer,
                "agent_answer": final_answer,
                "success": success,
                "time_seconds": question_time,
                "steps_taken": len(result.get("completed", []))
            })
            
            print(f"\n✅ Question {idx + 1} completed in {question_time:.1f}s")
            print(f"Agent Answer: {final_answer}")
            
        except Exception as e:
            print(f"\n❌ Question {idx + 1} failed: {e}")
            results.append({
                "question_num": idx + 1,
                "question": question,
                "expected": expected_answer,
                "agent_answer": f"ERROR: {str(e)}",
                "success": False,
                "time_seconds": time.time() - question_start,
                "steps_taken": 0
            })
    
    # Print summary
    total_time = time.time() - start_time
    print("\n" + "=" * 80)
    print("📊 MINI-BENCHMARK RESULTS")
    print("=" * 80)
    
    successful = sum(1 for r in results if r["success"])
    print(f"Questions Attempted: {len(results)}")
    print(f"Successful: {successful}/{len(results)} ({successful/len(results)*100:.1f}%)")
    print(f"Total Time: {total_time:.1f}s ({total_time/60:.1f} minutes)")
    print(f"Avg Time/Question: {total_time/len(results):.1f}s")
    print()
    
    # Detailed results
    for r in results:
        status = "✅" if r["success"] else "❌"
        print(f"{status} Q{r['question_num']}: {r['time_seconds']:.1f}s, {r['steps_taken']} steps")
        print(f"   Expected: {r['expected'][:100]}")
        print(f"   Got: {r['agent_answer'][:100]}")
        print()
    
    # Save results
    results_file = f"gaia_mini_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    with open(results_file, "w") as f:
        f.write("GAIA MINI-BENCHMARK RESULTS\n")
        f.write("=" * 80 + "\n\n")
        for r in results:
            f.write(f"Question {r['question_num']}:\n")
            f.write(f"  Question: {r['question']}\n")
            f.write(f"  Expected: {r['expected']}\n")
            f.write(f"  Agent Answer: {r['agent_answer']}\n")
            f.write(f"  Success: {r['success']}\n")
            f.write(f"  Time: {r['time_seconds']:.1f}s\n")
            f.write(f"  Steps: {r['steps_taken']}\n\n")
    
    print(f"📄 Results saved to: {results_file}")
    print("\n" + "=" * 80)
    
    if successful >= len(results) * 0.5:
        print("🎉 VIABILITY CHECK PASSED - Ready for full benchmark!")
    else:
        print("⚠️  VIABILITY CHECK NEEDS IMPROVEMENT - Review failures before full run")
    
    print("=" * 80)
    
    return results


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run GAIA mini-benchmark")
    parser.add_argument(
        "--questions",
        type=int,
        default=3,
        help="Number of questions to test (default: 3, max: 5)"
    )
    
    args = parser.parse_args()
    
    # Validate
    if args.questions < 1 or args.questions > 5:
        print("❌ Number of questions must be between 1 and 5")
        sys.exit(1)
    
    # Run test
    run_gaia_mini_test(args.questions)
