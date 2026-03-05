import asyncio
import logging
from execution.action_router import ActionRouter

async def test_dynamic_registry():
    logging.basicConfig(level=logging.INFO)
    print("=== ACTION ROUTER DYNAMIC REGISTRY TEST ===")
    
    router = ActionRouter(enable_policy=False)
    
    # Define a mock executor
    class MockExecutor:
        async def execute(self, code: str):
            print(f"Executing mock code: {code}")
            return {"success": True, "output": f"Mock output for: {code}"}
    
    # Register under a new name
    router.register_grounded_executor("custom_tool", MockExecutor())
    
    # Route to it
    result = await router._exec_grounded_plan({
        "tool": "custom_tool",
        "code": "print('hello from dynamic tool')"
    })
    
    print(f"Result: {result}")
    assert result["success"] is True
    print("=== TEST PASSED ===")

if __name__ == "__main__":
    asyncio.run(test_dynamic_registry())
