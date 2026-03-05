from groq import Groq, AsyncGroq, InternalServerError, APIConnectionError
import os
import json
import base64
import httpx
from models.router import BaseModel
import asyncio

PLANNER_PROMPT = r"""
You are an intelligent OS Automation Planner.
Your goal is to translate user requests into SEMANTIC ACTIONS.
DO NOT WRITE RAW CODE.

SYSTEM: Windows 11
TASK: {task}
CURRENT APP: {app_name}
CONTEXT: {context}

RECENT HISTORY:
{history}

TOOL STATS:
{tool_stats}

AVAILABLE SEMANTIC ACTIONS:
- open_app (app_name: str) -> Launches or focuses an application.
- click_element (target: str, description: str, right_click: bool) -> Clicks buttons/links. Target is the text label.
- type_text (text: str, target: str, submit: bool) -> Types text. Target is the input field label.
- shortcut (keys: str) -> Sends global hotkeys (e.g., "^s" for Save, "%{{F4}}" for Alt+F4).
- wait (seconds: int) -> Pauses execution.
- complete (reason: str) -> Marks task as finished.

OUTPUT FORMAT (JSON ONLY):
{{
  "reasoning": "Step-by-step logic...",
  "status": "in_progress|complete",
  "plan": [
    {{
      "action": "action_name",
      "params": {{ "param_key": "param_value" }},
      "verify": "What visual change to expect"
    }}
  ]
}}

EXAMPLE:
Task: "Save to desktop"
{{
  "reasoning": "I need to open the save dialog and type the path.",
  "status": "in_progress",
  "plan": [
    {{ "action": "shortcut", "params": {{ "keys": "^s" }}, "verify": "Save dialog appears" }},
    {{ "action": "type_text", "params": {{ "text": r"%USERPROFILE%\Desktop\file.txt", "submit": true }}, "verify": "File saved" }}
  ]
}}
"""

class PlannerKimi(BaseModel):
    def __init__(self):
        self.api_key = os.getenv("KIMI_API_KEY")
        self.base_url = "https://api.moonshot.cn/v1"

    async def call(self, task, screenshot, context, tool_stats, history="None yet"):
        app_name = context.get("app", "Unknown")
        prompt = PLANNER_PROMPT.format(
            task=task,
            app_name=app_name,
            context=json.dumps(context),
            tool_stats=json.dumps(tool_stats, indent=2),
            history=history
        )
        
        payload = {
            "model": "kimi-2.5",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{screenshot}"}}
                    ]
                }
            ],
            "response_format": {"type": "json_object"}
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

class PlannerDeepSeek(BaseModel):
    def __init__(self):
        self.api_key = os.getenv("DEEPSEEK_API_KEY")
        self.base_url = "https://api.deepseek.com"

    async def call(self, task, screenshot, context, tool_stats, history="None yet"):
        app_name = context.get("app", "Unknown")
        prompt = PLANNER_PROMPT.format(
            task=task,
            app_name=app_name,
            context=json.dumps(context),
            tool_stats=json.dumps(tool_stats, indent=2),
            history=history
        )
        
        payload = {
            "model": "deepseek-chat",
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"}
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


class PlannerGroq(BaseModel):
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = AsyncGroq(api_key=self.api_key)
        self.primary_model = "meta-llama/llama-4-scout-17b-16e-instruct"
        self.fallback_model = "llama-3.3-70b-versatile"

    async def call(self, task, screenshot, context, tool_stats, history="None yet"):
        app_name = context.get("app", "Unknown")
        prompt = PLANNER_PROMPT.format(
            task=task,
            app_name=app_name,
            context=json.dumps(context),
            tool_stats=json.dumps(tool_stats, indent=2),
            history=history
        )
        
        max_retries = 3
        current_model = self.primary_model
        
        for attempt in range(max_retries + 1):
            try:
                completion = await self.client.chat.completions.create(
                    model=current_model,
                    messages=[{
                        "role": "user",
                        "content": prompt
                    }],
                    temperature=0.1,
                    max_completion_tokens=1024,
                    top_p=1,
                    response_format={"type": "json_object"}
                )
                return completion.choices[0].message.content
                
            except (InternalServerError, APIConnectionError) as e:
                # Handle 503 Over Capacity or connection issues
                is_over_capacity = "over capacity" in str(e).lower() or "503" in str(e)
                
                if is_over_capacity or attempt < max_retries:
                    wait_time = (2 ** attempt) + 1
                    print(f"[PLANNER] Model {current_model} busy or error. Retrying in {wait_time}s... (Attempt {attempt+1}/{max_retries})")
                    
                    # On second failure or if specifically over capacity, switch to fallback model
                    if attempt >= 1 or is_over_capacity:
                        print(f"[PLANNER] Switching to fallback model: {self.fallback_model}")
                        current_model = self.fallback_model
                        
                    await asyncio.sleep(wait_time)
                else:
                    raise e
        
        raise Exception("Failed to get response from Groq after multiple retries and model fallback.")
