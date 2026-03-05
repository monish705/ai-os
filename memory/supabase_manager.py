import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

class SupabaseManager:
    def __init__(self):
        url: str = os.environ.get("SUPABASE_URL")
        key: str = os.environ.get("SUPABASE_KEY")
        if not url or not key:
            print("[SUPABASE] Warning: SUPABASE_URL or SUPABASE_KEY not found in .env")
            self.client = None
        else:
            self.client: Client = create_client(url, key)
            print("[SUPABASE] Client initialized")

    def get_skill(self, skill_id: str):
        if not self.client: return None
        result = self.client.table("skills").select("*").eq("id", skill_id).single().execute()
        return result.data

    def search_skills_by_app(self, app_name: str):
        if not self.client: return []
        result = self.client.table("skills").select("*").ilike("app", f"%{app_name}%").execute()
        return result.data

    def log_execution(self, skill_id: str, tool_used: str, success: bool, duration_ms: int, error_message: str = None, screenshot_before: str = None, screenshot_after: str = None):
        if not self.client: return
        user_id = os.environ.get("USER_ID", "default_user")
        data = {
            "skill_id": skill_id,
            "user_id": user_id,
            "tool_used": tool_used,
            "success": success,
            "duration_ms": duration_ms,
            "error_message": error_message,
            "screenshot_before": screenshot_before,
            "screenshot_after": screenshot_after
        }
        self.client.table("executions").insert(data).execute()
        
        # Update stats via RPC
        if success:
            self.client.rpc("increment_tool_success", {
                "skill_id_param": skill_id,
                "tool_param": tool_used,
                "duration_param": duration_ms
            }).execute()
        else:
            self.client.rpc("increment_tool_failure", {
                "skill_id_param": skill_id,
                "tool_param": tool_used
            }).execute()

    def create_skill(self, name: str, app: str, category: str, tool_implementations: dict):
        if not self.client: return None
        user_id = os.environ.get("USER_ID", "default_user")
        data = {
            "name": name,
            "user_id": user_id,
            "app": app,
            "category": category,
            "tool_implementations": tool_implementations
        }
        result = self.client.table("skills").insert(data).execute()
        return result.data[0] if result.data else None
