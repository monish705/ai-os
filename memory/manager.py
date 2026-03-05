"""Layer 5 - Persistent Memory System: SQLite for local storage, Supabase for cloud, Mem0 for semantic search"""
import sqlite3
import json
import time
import os
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from memory.supabase_manager import SupabaseManager
from memory.mem0_manager import Mem0Manager

load_dotenv()


class MemoryManager:
    def __init__(self):
        # Local SQLite for audit/local caching
        db_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "workspace",
            "memory.db"
        )
        
        print(f"[MEMORY] Connecting to local SQLite: {db_path}")
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        
        # Cloud Storage (Supabase)
        self.supabase = SupabaseManager()
        
        # Semantic Search (Mem0)
        self.mem0 = Mem0Manager()
        
        # Local Embedding (Fallback)
        print("[MEMORY] Loading local embedding model...")
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        print("[MEMORY] Embedding model loaded")
        
        self._init_schema()

    def _init_schema(self):
        """Initialize local SQLite schema for caching/audit"""
        cursor = self.conn.cursor()
        
        # Audit log (local copy)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action_type TEXT NOT NULL,
                target TEXT,
                params TEXT,
                result TEXT,
                snapshot_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()

    # --- GROUNDED SKILLS & EXECUTIONS ---

    def find_skill_for_task(self, task: str, user_id: str = "default_user"):
        """Get skill ID from Mem0 semantic search"""
        memories = self.mem0.retrieve(task, top_k=1)
        if memories:
            skill_id = memories[0].get("metadata", {}).get("skill_id")
            if skill_id:
                return self.supabase.get_skill(skill_id)
        return None

    def log_execution_result(self, skill_id: str, tool: str, success: bool, duration: int, error: str = None, before: str = None, after: str = None):
        """Log execution and update stats in Supabase"""
        self.supabase.log_execution(
            skill_id=skill_id,
            tool_used=tool,
            success=success,
            duration_ms=duration,
            error_message=error,
            screenshot_before=before,
            screenshot_after=after
        )
        
        # Record in Mem0 as well for better future search
        if success:
            self.mem0.store_action_result({"action_type": f"skill_{skill_id}"}, True, f"Executed tool {tool} successfully")

    # --- LEGACY SUPPORT (Optional) ---
    
    def store_action_result(self, action: dict, verified: bool, details: str):
        """Bridge to Mem0 and local log"""
        self.mem0.store_action_result(action, verified, details)
        
        # Local log
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO audit_log (action_type, target, params, result)
            VALUES (?, ?, ?, ?)
        """, (
            action.get("action_type", "unknown"),
            str(action.get("params", {}).get("path", "")),
            json.dumps(action.get("params", {})),
            json.dumps({"verified": verified, "details": details})
        ))
        self.conn.commit()

    def retrieve(self, goal: str, top_k=5) -> list:
        """Search Mem0"""
        return self.mem0.retrieve(goal, top_k=top_k)

    def _get_embedding(self, text: str):
        embedding = self.embedding_model.encode(text)
        return embedding.tolist()

    def close(self):
        self.conn.close()
