"""
AI-OS Agent Server v6 - Integrated Edition

Uses the unified v6 orchestrator which integrates:
- Hierarchical Planning (Strategic)
- GAIAAgent (Tactical)
- Mem0 (Memory)
- ActionRouterV3 (Specialized Tools)
"""

import os
import sys

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import uvicorn

from orchestrator.unified_agent import get_orchestrator

app = FastAPI(title="AI-OS v6", description="Integrated Strategic & Tactical Mode")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Models
# ============================================================================

class ResetRequest(BaseModel):
    instruction: str

class StepRequest(BaseModel):
    instruction: str
    screenshot_base64: str
    step_count: int = 0

class StepResponse(BaseModel):
    thinking: Optional[str] = None
    command: Optional[str] = None
    command_type: Optional[str] = None
    expected_result: Optional[str] = None
    confidence: Optional[float] = None
    step: int = 0
    subtask: Optional[str] = None
    subtask_id: Optional[str] = None
    done: bool = False
    error: Optional[str] = None

# ============================================================================
# Endpoints
# ============================================================================

@app.get("/health")
def health():
    api_key = os.getenv("GROQ_API_KEY")
    return {
        "status": "ok",
        "version": "6.0",
        "mode": "integrated",
        "api_key_set": bool(api_key),
        "capabilities": ["gui", "terminal", "python", "file", "browser"],
        "tactical_engine": "GAIAAgent",
        "strategic_engine": "HierarchicalPlanner"
    }

@app.post("/reset")
def reset(request: ResetRequest):
    try:
        orch = get_orchestrator()
        result = orch.initialize(request.instruction)
        return result
    except Exception as e:
        return {"status": "error", "error": str(e)}

@app.post("/step", response_model=StepResponse)
def step(request: StepRequest):
    try:
        orch = get_orchestrator()
        if not orch.context:
            orch.initialize(request.instruction)
        
        result = orch.step(request.screenshot_base64)
        return StepResponse(**result)
    except Exception as e:
        return StepResponse(command="time.sleep(1)", command_type="python", error=str(e))

@app.get("/status")
def status():
    orch = get_orchestrator()
    return orch.get_status()

@app.get("/plan")
def get_plan():
    orch = get_orchestrator()
    if not orch.planner.current_plan:
        return {"plan": None}
    
    plan = orch.planner.current_plan
    return {
        "goal": plan.goal,
        "status": plan.status,
        "subtasks": [
            {"id": st.id, "description": st.description, "status": st.status.value, "domain": st.domain.value}
            for st in plan.subtasks
        ],
        "progress": plan.get_progress()
    }

@app.post("/feedback")
def feedback(subtask_id: str, success: bool, message: str = ""):
    """Receive execution feedback (BIDIRECTIONAL)"""
    orch = get_orchestrator()
    return orch.report_feedback(subtask_id, success, message)

# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  AI-OS AGENT SERVER v6")
    print("  INTEGRATED STRATEGIC & TACTICAL MODE")
    print("=" * 60)
    
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("❌ GROQ_API_KEY not set!")
        sys.exit(1)
    
    print("\nIntegrated Components:")
    print("  ✓ Strategic: Hierarchical Planner")
    print("  ✓ Tactical:  GAIAAgent Engine")
    print("  ✓ Memory:    Mem0/SQLite System")
    print("  ✓ Tools:     ActionRouterV3 (Browser, Terminal, etc.)")
    
    print("\nEndpoints:")
    print("  POST /reset    - Initialize")
    print("  POST /step     - Get action")
    print("  POST /feedback - Report result")
    print("-" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
