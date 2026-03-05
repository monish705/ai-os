import os
import json
import httpx
from models.router import BaseModel

CRITIC_PROMPT = """
You are verifying if a computer automation task succeeded.

TASK: {task}
EXPECTED RESULT: {expected}

Analyze the screenshots (before and after) and determine:
1. Did the expected change occur?
2. Are there any errors visible?

Return ONLY valid JSON:
{{
  "success": true|false,
  "reasoning": "What you see in the screenshots",
  "confidence": 0.0-1.0,
  "issues": []
}}
"""

class CriticGemini(BaseModel):
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models"

    async def call(self, task, expected, before, after):
        prompt = CRITIC_PROMPT.format(task=task, expected=expected)
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": before}},
                        {"inline_data": {"mime_type": "image/png", "data": after}}
                    ]
                }
            ]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/gemini-2.0-flash:generateContent?key={self.api_key}",
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            # Clean possible markdown code blocks
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            return text

class CriticLlama(BaseModel):
    def __init__(self):
        self.api_key = os.getenv("TOGETHER_API_KEY")
        self.base_url = "https://api.together.xyz/v1"

    async def call(self, task, expected, before, after):
        prompt = CRITIC_PROMPT.format(task=task, expected=expected)
        
        payload = {
            "model": "meta-llama/Llama-4-Scout-8B-Vision",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{before}"}},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{after}"}}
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
