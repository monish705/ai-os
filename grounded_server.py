import os
import json
import logging
import base64
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from memory.manager import MemoryManager
from models.router import ModelRouter
from models.planner import PlannerKimi, PlannerDeepSeek
from models.critic import CriticGemini, CriticLlama
from execution.action_router import ActionRouter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI-OS Grounded Server")

# Initialize components
memory = MemoryManager()
router = ModelRouter()
action_router = ActionRouter(enable_policy=True)

# Register models
router.register_planner("kimi-2.5", PlannerKimi())
router.register_planner("deepseek-v3", PlannerDeepSeek())
router.register_critic("gemini-flash", CriticGemini())
router.register_critic("llama-4-scout", CriticLlama())

class TaskRequest(BaseModel):
    task: str
    screenshot: str
    context: dict

@app.websocket("/ws/{user_id}")
async def grounded_task_handler(websocket: WebSocket, user_id: str):
    await websocket.accept()
    logger.info(f"User {user_id} connected via WebSocket")
    
    try:
        while True:
            data = await websocket.receive_json()
            message_type = data.get("type")
            
            if message_type == "task":
                task = data.get("task")
                screenshot = data.get("screenshot")
                context = data.get("context", {})
                
                # 1. Memory Check
                skill = memory.find_skill_for_task(task, user_id)
                tool_stats = skill.get("tool_stats", {}) if skill else {}
                
                # 2. Planning
                plan_raw = await router.plan(
                    task=task,
                    screenshot=screenshot,
                    context=context,
                    tool_stats=tool_stats
                )
                
                plan = json.loads(plan_raw)
                
                # 3. Send Plan to Client for execution (Hybrid approach)
                # Or execute on server if it's a server-side action
                await websocket.send_json({
                    "type": "plan",
                    "plan": plan,
                    "skill_id": skill["id"] if skill else None
                })
                
            elif message_type == "result":
                # Received result from client executor
                result_data = data.get("result")
                skill_id = data.get("skill_id")
                task = data.get("task")
                expected = data.get("expected")
                before = data.get("screenshot_before")
                after = data.get("screenshot_after")
                
                # 4. Criticism (Verification)
                verification_raw = await router.verify(
                    task=task,
                    expected=expected,
                    before=before,
                    after=after
                )
                verification = json.loads(verification_raw)
                
                # 5. Memory Update
                if skill_id:
                    memory.log_execution_result(
                        skill_id=skill_id,
                        tool=result_data.get("tool"),
                        success=verification.get("success", False),
                        duration=result_data.get("duration_ms", 0),
                        error=result_data.get("error"),
                        before=before,
                        after=after
                    )
                
                await websocket.send_json({
                    "type": "complete",
                    "success": verification.get("success", False),
                    "reasoning": verification.get("reasoning"),
                    "details": verification
                })
                
    except WebSocketDisconnect:
        logger.info(f"User {user_id} disconnected")
    except Exception as e:
        logger.error(f"Error in grounded handler: {e}")
        await websocket.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
