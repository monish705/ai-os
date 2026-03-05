import os
import json
from memory.supabase_manager import SupabaseManager

class SkillLibrary:
    """
    Persistent Skill Library for AI-OS.
    Wraps SupabaseManager to provide a clean interface for skill retrieval and storage.
    """
    def __init__(self):
        self.db = SupabaseManager()

    def store_success_sequence(self, goal, steps, app="system"):
        """Save a successful sequence of actions as a reusable skill"""
        name = f"Sequence for: {goal[:50]}"
        tool_implementations = {
            "steps": steps,
            "metadata": {
                "total_steps": len(steps),
                "app": app
            }
        }
        return self.db.create_skill(name, app, "automated_sequence", tool_implementations)

    def find_relevant_skill(self, task_description):
        """Search for skills related to the current task"""
        # Basic keyword search for now
        keywords = task_description.lower().split()
        all_skills = []
        
        # This is a mock-up of semantic search - ideally uses embeddings
        # For now, we'll just check if keywords match skill names or apps
        for kw in keywords:
            skills = self.db.search_skills_by_app(kw)
            if skills:
                all_skills.extend(skills)
        
        return all_skills[:3] # Return top 3 matches

    def log_task_execution(self, skill_id, action, result, success):
        """Log individual steps of a skill for performance tracking"""
        self.db.log_execution(
            skill_id=skill_id,
            tool_used=action,
            success=success,
            duration_ms=0, # Placeholder
            error_message=result if not success else None
        )
