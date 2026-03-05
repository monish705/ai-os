"""Layer 4 - Multi-Model Orchestrator: Groq API integration with Vision support"""
import os
import json
import time
from groq import Groq
from dotenv import load_dotenv
from collections import deque

load_dotenv()


class RateLimiter:
    """Token bucket rate limiter for Groq API"""
    
    def __init__(self, rpm_limit=30, tokens_per_minute=14400):
        self.rpm_limit = rpm_limit
        self.tokens_per_minute = tokens_per_minute
        self.request_times = deque()
        
    def wait_if_needed(self):
        """Wait if we're hitting rate limits"""
        now = time.time()
        while self.request_times and now - self.request_times[0] > 60:
            self.request_times.popleft()
        
        if len(self.request_times) >= self.rpm_limit:
            sleep_time = 60 - (now - self.request_times[0])
            if sleep_time > 0:
                print(f"[RATE LIMIT] Waiting {sleep_time:.1f}s...")
                time.sleep(sleep_time)
        self.request_times.append(time.time())


class ModelClient:
    def __init__(self, model: str, system_prompt: str, rate_limiter: RateLimiter):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model
        self.system_prompt = system_prompt
        self.rate_limiter = rate_limiter

    def call(self, messages: list, images: list = None) -> str:
        """
        Call Groq API with rate limiting and Vision support
        
        Args:
            messages: List of message strings or dicts
            images: List of base64-encoded images for vision models
            
        Returns:
            Model response as string
        """
        self.rate_limiter.wait_if_needed()
        
        formatted_messages = []
        
        # System prompt
        formatted_messages.append({
            "role": "system", 
            "content": self.system_prompt
        })
        
        # User messages + Images
        # We combine the last text message with the image(s) for the vision model
        
        # 1. Add any text messages from history
        for msg in messages:
            if isinstance(msg, str):
                formatted_messages.append({"role": "user", "content": msg})
            elif isinstance(msg, dict):
                formatted_messages.append(msg)

        # 2. If we have images, attach them to the latest user message
        if images:
            # ✅ VISION FIX: Format for Llama 3.2 Vision
            # Groq expects content to be a list of dicts for multimodal
            
            # Get the last text message to combine with image
            last_text = ""
            if formatted_messages and formatted_messages[-1]["role"] == "user":
                last_msg = formatted_messages.pop()  # Remove it to reconstruct as multimodal
                last_text = last_msg["content"]
            
            content_block = []
            
            # Add the text
            if last_text:
                content_block.append({"type": "text", "text": last_text})
                
            # Add the images
            for img_b64 in images:
                content_block.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_b64}"
                    }
                })
            
            # Append the multimodal message
            formatted_messages.append({
                "role": "user",
                "content": content_block
            })
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=formatted_messages,
                max_tokens=4096,
                temperature=0.7
            )
            return response.choices[0].message.content
        
        except Exception as e:
            print(f"[ERROR] Groq API call failed: {e}")
            return json.dumps({"error": str(e), "fallback": True})


# Shared rate limiter
rate_limiter = RateLimiter(
    rpm_limit=int(os.getenv("GROQ_RPM_LIMIT", 30)),
    tokens_per_minute=int(os.getenv("GROQ_TOKENS_PER_MINUTE", 14400))
)

# --- THE THREE MODELS ---

# PLANNER: Needs high reasoning, text-only is fine
planner = ModelClient(
    model=os.getenv("PLANNER_MODEL", "llama-3.3-70b-versatile"),
    system_prompt="""You are a task planner. Given a goal and system state, create a detailed
task graph. Output ONLY valid JSON with this structure:
{
  "goal": "original goal",
  "steps": [
    {
      "id": 1,
      "action": "what to do",
      "depends_on": [], // step IDs that must complete first
      "autonomy_tier": "autonomous|confirm|human_loop",
      "estimated_duration": "seconds",
      "rollback_plan": "how to undo if this fails"
    }
  ]
}
Be thorough. Every step must be atomic and verifiable.""",
    rate_limiter=rate_limiter
)

# EXECUTOR: Needs to SEE where to click - UPGRADED TO VISION
executor = ModelClient(
    model=os.getenv("EXECUTOR_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),  # ✅ VISION ENABLED
    system_prompt="""You are an action executor with VISION. You can see screenshots of the system.
    
    You have access to ONLY these specific tools. DO NOT invent new ones:
    
    1. "command_run": Execute a bash command.
       - Use this for: mkdir, ls, curl, pip install, python server.py, etc.
       - Params: {"command": "string"}
       
    2. "file_write": Create or overwrite a file.
       - Params: {"content": "string"}
       
    3. "file_read": Read a file's content.
       - Params: {}
       
    4. "package_install": Install via apt-get (system packages only).
       - Params: {}
       
    5. "service_start": Start a systemd service.
       - Params: {}
    
    6. "screenshot": Capture current screen state.
       - Params: {}
    
    7. "mouse_click": Click at coordinates.
       - Params: {"x": int, "y": int}
    
    8. "keyboard_type": Type text.
       - Params: {"text": "string"}

    CRITICAL RULES:
    - To create a directory, use "command_run" with "mkdir -p <path>".
    - To check status, use "command_run" with "ps" or "ls".
    - NEVER output "create_directory", "make_folder", or any other invented action.
    - When you receive a screenshot, analyze it and reference what you see in your reason.
    
    Output ONLY valid JSON:
    {
      "type": "one_of_the_above_tools",
      "target": "file_path_or_package_name",
      "params": { ... },
      "reason": "why this action (reference screenshot if provided)",
      "confidence": 0.0-1.0
    }
    Be precise. If unsure, set confidence below 0.7.""",
    rate_limiter=rate_limiter
)

# CRITIC: Needs to SEE if the action worked - UPGRADED TO VISION
critic = ModelClient(
    model=os.getenv("CRITIC_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),  # ✅ VISION ENABLED
    system_prompt="""You are a critic/verifier with VISION. You can see screenshots before and after actions.

When reviewing actions:
- Compare before/after screenshots to verify changes
- Look for error messages or warning dialogs
- Verify UI state matches expected outcome
- Check if the action had unintended side effects

Output ONLY valid JSON:
{
  "approved": true|false,
  "reason": "why approved or rejected (reference what you see in screenshots)",
  "issues": ["list of any problems found"],
  "suggestion": "if rejected, what should be done instead"
}
Be skeptical. Assume errors exist until proven otherwise.""",
    rate_limiter=rate_limiter
)
