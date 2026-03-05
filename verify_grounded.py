import asyncio
import json
import base64
from grounded_server import memory, router, action_router

async def verify_grounded_flow():
    print("=== GROUNDED FLOW VERIFICATION ===")
    
    # 1. Setup mock skill in Supabase/Memory
    # (In a real scenario, this would already exist or be learned)
    skill_id = "550e8400-e29b-41d4-a716-446655440000"
    mock_skill = {
        "id": skill_id,
        "name": "word_save_pdf",
        "app": "Microsoft Word",
        "tool_stats": {
            "com": {"success_count": 47, "total_attempts": 50, "avg_duration_ms": 300}
        },
        "tool_implementations": {
            "com": {
                "language": "python",
                "code": "import win32com.client\nword = win32com.client.Dispatch('Word.Application')\ndoc = word.ActiveDocument\ndoc.ExportAsFixedFormat('output.pdf', 17)"
            }
        }
    }
    
    # Mock memory search
    print("1. Mocking memory search...")
    # memory.mem0.add("Save Word document as PDF", metadata={"skill_id": skill_id})
    
    # 2. Simulate Planning
    print("2. Simulating planning...")
    task = "Save this Word document as PDF"
    # Mocking a screenshot (blank)
    screenshot = base64.b64encode(b"fake_screenshot_data").decode()
    context = {"app": "Microsoft Word"}
    
    # We call the router directly for verification
    plan_raw = await router.plan(
        task=task,
        screenshot=screenshot,
        context=context,
        tool_stats=mock_skill["tool_stats"]
    )
    print(f"PLAN: {plan_raw}")
    
    # 3. Simulate Execution
    print("3. Simulating execution (COM)...")
    plan = json.loads(plan_raw)
    tool = plan["tool"]
    code = plan["plan"][0]["code"]
    
    # In verification, we just check if it routes correctly
    # We won't actually run win32com unless Word is open
    print(f"Selected Tool: {tool}")
    print(f"Code Snippet: {code[:100]}...")
    
    # 4. Simulate Criticism
    print("4. Simulating criticism...")
    # Mocking before/after screenshots
    before = screenshot
    after = screenshot
    
    verification_raw = await router.verify(
        task=task,
        expected=plan["plan"][0]["verify"],
        before=before,
        after=after
    )
    print(f"VERIFICATION: {verification_raw}")
    
    print("=== VERIFICATION COMPLETE ===")

if __name__ == "__main__":
    asyncio.run(verify_grounded_flow())
