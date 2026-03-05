"""
Vision Controller - Universal Fallback for Universal Computer Use

Uses Llama-3.2-Vision to translate visual descriptions into pixel coordinates.
This is the 'Last Resort' lane in the Hybrid Architecture.
"""

import os
import json
import base64
from typing import Dict, Any, Optional, Tuple
from groq import Groq

class VisionController:
    """
    Coordinates screenshot analysis via Vision LLMs to find UI elements.
    """
    
    def __init__(self, model: str = "llama-3.2-90b-vision-preview"):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = Groq(api_key=self.api_key) if self.api_key else None
        self.model = model
        
    def find_element(self, screenshot_b64: str, element_description: str) -> Dict[str, Any]:
        """
        Takes a screenshot and a description, returns [x, y] coordinates.
        """
        if not self.client:
            return {"status": "error", "error": "No Groq API key"}
            
        prompt = f"""Identify the pixel coordinates (x, y) for the following element: "{element_description}"
The image provided is a 1920x1080 screenshot of a Windows desktop.

Output ONLY in JSON format:
{{
  "thinking": "Reasoning about the element's location",
  "point": [x, y],
  "confidence": 0.0-1.0
}}"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {{
                        "role": "user",
                        "content": [
                            {{"type": "text", "text": prompt}},
                            {{
                                "type": "image_url",
                                "image_url": {{
                                    "url": f"data:image/png;base64,{screenshot_b64}"
                                }}
                            }}
                        ]
                    }}
                ],
                max_tokens=300,
                response_format={{"type": "json_object"}}
            )
            
            result = json.loads(response.choices[0].message.content)
            return {
                "status": "success",
                "point": result.get("point"),
                "thinking": result.get("thinking"),
                "confidence": result.get("confidence", 0.0)
            }
            
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def execute_click(self, screenshot_b64: str, target_desc: str) -> Dict[str, Any]:
        """Convenience method for screenshot-to-click flow"""
        res = self.find_element(screenshot_b64, target_desc)
        if res["status"] == "success" and res["point"]:
            x, y = res["point"]
            # We don't perform the click here, we return the coordinates 
            # to the router which then calls pyautogui.
            return {"status": "success", "x": x, "y": y, "thinking": res["thinking"]}
        return res
