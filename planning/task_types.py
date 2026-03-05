"""
Planning Task Types - Pydantic models for hierarchical planning
"""
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime


class SubtaskDomain(str, Enum):
    """Domain categorization for subtasks"""
    FILE = "file"           # File/folder operations
    SYSTEM = "system"       # Process, disk, system checks
    WEB = "web"             # Web search, browser actions
    GUI = "gui"             # Mouse, keyboard, screenshot
    REPORT = "report"       # Document creation


class SubtaskStatus(str, Enum):
    """Status of a subtask"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class Subtask(BaseModel):
    """A single subtask in the execution plan"""
    id: str = Field(..., description="Unique identifier")
    description: str = Field(..., description="What to accomplish")
    domain: SubtaskDomain = Field(..., description="Type of operation")
    dependencies: List[str] = Field(default_factory=list, description="IDs of subtasks that must complete first")
    status: SubtaskStatus = Field(default=SubtaskStatus.PENDING)
    priority: int = Field(default=5, ge=1, le=10, description="1=highest, 10=lowest")
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
    result: Optional[str] = Field(default=None, description="Execution result or output")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    
    def can_execute(self, completed_ids: set) -> bool:
        """Check if all dependencies are satisfied"""
        return all(dep in completed_ids for dep in self.dependencies)


class CriticFeedback(BaseModel):
    """Feedback from the Critic model"""
    subtask_id: str
    success: bool
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    suggestions: List[str] = Field(default_factory=list)
    should_retry: bool = False


class ExecutionPlan(BaseModel):
    """A complete execution plan with ordered subtasks"""
    goal: str = Field(..., description="Original user goal")
    subtasks: List[Subtask] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    status: Literal["planning", "executing", "completed", "failed"] = "planning"
    
    def get_next_subtask(self) -> Optional[Subtask]:
        """Get next executable subtask based on dependencies and priority"""
        completed_ids = {st.id for st in self.subtasks if st.status == SubtaskStatus.COMPLETED}
        
        pending = [
            st for st in self.subtasks 
            if st.status == SubtaskStatus.PENDING and st.can_execute(completed_ids)
        ]
        
        if not pending:
            return None
            
        # Sort by priority (lower = higher priority)
        return sorted(pending, key=lambda x: x.priority)[0]
    
    def is_complete(self) -> bool:
        """Check if all subtasks are completed or skipped"""
        return all(
            st.status in [SubtaskStatus.COMPLETED, SubtaskStatus.SKIPPED] 
            for st in self.subtasks
        )
    
    def get_progress(self) -> Dict[str, int]:
        """Get progress statistics"""
        return {
            "total": len(self.subtasks),
            "completed": sum(1 for st in self.subtasks if st.status == SubtaskStatus.COMPLETED),
            "failed": sum(1 for st in self.subtasks if st.status == SubtaskStatus.FAILED),
            "pending": sum(1 for st in self.subtasks if st.status == SubtaskStatus.PENDING),
        }


class PlanResult(BaseModel):
    """Final result of plan execution"""
    success: bool
    goal: str
    summary: str
    subtask_results: List[Dict[str, Any]] = Field(default_factory=list)
    total_steps: int = 0
    duration_seconds: float = 0.0
