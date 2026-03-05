"""
Two-Stream Model Caller - Separates Thinking from Action

This implements the architecture from the document:
- Stream 1: Thinking (free-form, never executed)
- Stream 2: Action (strict JSON, validated, executed)
"""
import os
import json
import re
from groq import Groq
from dotenv import load_dotenv
from models.action_schema import ModelOutput, Action, ActionType

load_dotenv()


class TwoStreamModelCaller:
    """
    Calls the model and enforces two-stream separation.
    Thinking and action are completely separate.
    """
    
    def __init__(self, model: str = "llama-3.3-70b-versatile", role: str = "general"):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model
        self.role = role  # "executor", "critic", "planner"
        
    def call(self, context: str, step: str, images: list = None) -> ModelOutput:
        """
        Call model with two-stream prompt.
        
        Returns:
            ModelOutput with thinking (str) and action (Action)
        """
        prompt = self._build_two_stream_prompt(context, step)
        
        # Call Groq API
        messages = [{"role": "user", "content": prompt}]
        
        # Add images if provided (for vision models)
        if images:
            content_block = [{"type": "text", "text": prompt}]
            for img_b64 in images:
                content_block.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{img_b64}"}
                })
            messages = [{"role": "user", "content": content_block}]
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.7,
            max_tokens=2048
        )
        
        raw_output = response.choices[0].message.content
        
        # Parse the two streams
        return self._parse_two_streams(raw_output)
    
    def _build_two_stream_prompt(self, context: str, step: str) -> str:
        """Build prompt that enforces thinking/action separation (v2 - Hybrid)"""
        
        # List of valid action types for the prompt
        action_types = [at.value for at in ActionType]
        action_types_str = ", ".join(action_types)
        
        return f"""You are an OS control agent. You must output EXACTLY two things:

1. THINKING (between <thinking> and </thinking> tags):
   - Reason freely here. Think through the problem.
   - This output is NEVER executed. It is purely for reasoning.

2. ACTION (between <action> and </action> tags):
   - Output EXACTLY ONE JSON object. Nothing else.
   - Must conform to this schema:
     {{
       "action_type": one of [{action_types_str}],
       "target": "what this acts on",
       "params": {{...action-specific params...}},
       "confidence": 0.0 to 1.0,
       "reason": "why this action"
     }}

=== VALID ACTION EXAMPLES ===

Example 1 - Terminal command (use absolute paths!):
<action>
{{"action_type": "command_run", "target": "/home/ubuntu/project", "params": {{"command": "mkdir -p /home/ubuntu/project && ls -la /home/ubuntu/project"}}, "confidence": 0.95, "reason": "Create and list directory"}}
</action>

Example 2 - Create directory (direct, no terminal):
<action>
{{"action_type": "dir_create", "target": "/home/ubuntu/myproject", "params": {{"path": "/home/ubuntu/myproject"}}, "confidence": 0.95, "reason": "Create project directory"}}
</action>

Example 3 - Write file (direct, no terminal):
<action>
{{"action_type": "file_write", "target": "/home/ubuntu/app.py", "params": {{"path": "/home/ubuntu/app.py", "content": "print('Hello World')", "append": false}}, "confidence": 0.95, "reason": "Create Python script"}}
</action>

Example 4 - Edit file (find/replace, no terminal):
<action>
{{"action_type": "file_edit", "target": "/home/ubuntu/app.py", "params": {{"path": "/home/ubuntu/app.py", "find": "Hello", "replace": "Hi", "count": -1}}, "confidence": 0.90, "reason": "Replace Hello with Hi"}}
</action>

Example 5 - Read file:
<action>
{{"action_type": "file_read", "target": "/home/ubuntu/config.yaml", "params": {{"path": "/home/ubuntu/config.yaml"}}, "confidence": 0.95, "reason": "Read config file"}}
</action>

Example 6 - Install package:
<action>
{{"action_type": "package_install", "target": "flask", "params": {{"package": "flask", "manager": "pip"}}, "confidence": 0.90, "reason": "Install Flask"}}
</action>

Example 7 - Take screenshot:
<action>
{{"action_type": "screenshot", "target": "screen", "params": {{"compress": true}}, "confidence": 0.95, "reason": "Capture current screen"}}
</action>

Example 8 - Search web:
<action>
{{"action_type": "browser_search", "target": "google", "params": {{"query": "Python Flask tutorial"}}, "confidence": 0.85, "reason": "Search for tutorial"}}
</action>

*** CRITICAL RULES ***
- ALWAYS use ABSOLUTE paths starting with /
- NEVER use "cd" commands - they do NOT persist
- For file operations, prefer file_write/file_edit/file_read over terminal
- The working directory is: /home/ubuntu/ai-os

--- CONTEXT ---
{context}

--- CURRENT STEP ---
{step}

--- OUTPUT NOW (thinking first, then action) ---
"""
    
    def _parse_two_streams(self, raw: str) -> ModelOutput:
        """
        Extract thinking and action from model output.
        Thinking is between <thinking> tags.
        Action is between <action> tags.
        
        Robust parsing to handle:
        - &action> instead of <action>
        - Extra whitespace
        - Missing closing tags
        """
        # Clean up common malformations
        cleaned = raw.replace("&action>", "<action>")
        cleaned = cleaned.replace("&/action>", "</action>")
        cleaned = cleaned.replace("& action>", "<action>")
        
        # Extract thinking
        think_match = re.search(r'<thinking>(.*?)</thinking>', cleaned, re.DOTALL)
        thinking = think_match.group(1).strip() if think_match else ""
        
        # Extract action - try multiple patterns
        action_match = re.search(r'<action>(.*?)</action>', cleaned, re.DOTALL)
        
        if not action_match:
            # Try to find JSON object directly
            json_match = re.search(r'\{[^{}]*"action_type"[^{}]*\}', cleaned, re.DOTALL)
            if json_match:
                action_raw = json_match.group(0).strip()
            else:
                raise ValueError(f"No action block found in model output. Raw output:\n{raw}")
        else:
            action_raw = action_match.group(1).strip()
        
        # Parse JSON
        try:
            action_dict = json.loads(action_raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"Action is not valid JSON: {e}\nRaw action:\n{action_raw}")
        
        # Validate against Pydantic schema
        try:
            action = Action(**action_dict)
        except Exception as e:
            raise ValueError(f"Action failed schema validation: {e}\nAction dict: {action_dict}")
        
        return ModelOutput(thinking=thinking, action=action)
    
    def call_simple(self, prompt: str) -> str:
        """Simple call for non-action responses (critic, etc.)"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=1024
        )
        return response.choices[0].message.content
