"""
Self-Hosted Mem0 Memory System Integration v9 - SUCCESSFUL STABILIZATION

KEY FIXES:
1. Explicit 384-dim force in vector_store config.
2. Fresh workspace path to bypass any hidden system-level cache.
3. Added robust error handling for varying Mem0 search return types.
"""

import os
import json
import time
import shutil
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

try:
    from mem0 import Memory
    MEM0_AVAILABLE = True
except ImportError:
    MEM0_AVAILABLE = False

class Mem0Manager:
    def __init__(self, user_id: str = "ai_os_agent"):
        self.user_id = user_id
        self.agent_id = "gaia_agent"
        # Unique v9 path
        self.db_path = os.path.join(os.getcwd(), "workspace", "qdrant_v9_384")
        
        if not MEM0_AVAILABLE:
            print("[MEMORY] Mem0 library not found.")
            return
            
        print(f"[MEMORY] Initializing FORCED 384-DIM LOCAL mem0 at {self.db_path}...")
        
        config = {
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "path": self.db_path,
                    "collection_name": "ai_os_v9",
                    "embedding_model_dims": 384,
                    "on_disk": True,
                }
            },
            "embedder": {
                "provider": "huggingface",
                "config": {
                    "model": "sentence-transformers/all-MiniLM-L6-v2",
                }
            },
            "llm": {
                "provider": "groq",
                "config": {
                    "model": "llama-3.3-70b-versatile",
                    "api_key": os.getenv("GROQ_API_KEY"),
                }
            }
        }
        
        try:
            if os.path.exists(self.db_path):
                shutil.rmtree(self.db_path, ignore_errors=True)
            os.makedirs(self.db_path, exist_ok=True)
            
            self.memory = Memory.from_config(config)
            print("[MEMORY] Self-hosted mem0 (384-dim) initialized successfully")
        except Exception as e:
            print(f"[MEMORY] Self-hosted init failed: {e}")
            self.memory = None

    def store_action_result(self, action: dict, verified: bool, details: str):
        if not self.memory: return
        msg = f"Action {action.get('action_type')} was {'successful' if verified else 'failed'}. Details: {details}"
        try:
            self.memory.add(msg, user_id=self.user_id, metadata={"type": "result"})
        except Exception as e:
            print(f"[MEMORY] Store Error: {e}")

    def retrieve(self, goal: str, top_k: int = 5) -> list:
        if not self.memory: return []
        try:
            results = self.memory.search(query=goal, user_id=self.user_id, limit=top_k)
            memories = []
            
            # Robust result parsing for different Mem0 versions
            for r in results:
                if isinstance(r, str):
                    memories.append({"summary": r, "metadata": {}})
                    continue
                    
                content = r.get("memory", r.get("content", r.get("text", "")))
                metadata = r.get("metadata", {})
                memories.append({
                    "summary": content,
                    "metadata": metadata
                })
            return memories
        except Exception as e:
            print(f"[MEMORY] Search Error: {e}")
            return []

if __name__ == "__main__":
    m = Mem0Manager()
    if m.memory:
        print("[TEST] Storing message...")
        m.store_action_result({"action_type": "setup_v9"}, True, "Verified 384-dim local search")
        time.sleep(2)
        print("[TEST] Searching message...")
        res = m.retrieve("setup")
        print(f"[TEST] Found {len(res)} results")
        for r in res:
            print(f" - {r['summary']}")
