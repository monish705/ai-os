"""
Vision Classifier - Multimodal Scene Intelligence

Uses Llama-3.2-Vision to analyze the screen and provide high-level context
to the router and executor.
"""

import os
import base64
from typing import Dict, Any, Optional
from groq import Groq
from enum import Enum

class SceneCategory(Enum):
    BROWSER = "browser"
    TERMINAL = "terminal"
    FILE_EXPLORER = "file_explorer"
    DESKTOP = "desktop"
    NATIVE_APP = "native_app"
    DIALOG = "dialog"
    CODE_EDITOR = "code_editor"
    GAME = "game"
    UNKNOWN = "unknown"

class VisionClassifier:
    """
    Leverages Vision LLMs to classify the current desktop scene and 
    extract semantic context for the Hybrid Controller.
    """
    
    def __init__(self, model: str = "llama-3.2-90b-vision-preview"):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = Groq(api_key=self.api_key) if self.api_key else None
        self.model = model
        
    def classify_scene(self, screenshot_b64: str) -> Dict[str, Any]:
        """
        Analyzes the screenshot and returns a category + detailed description.
        """
        if not self.client:
            return {"category": "unknown", "description": "No Groq API key found."}
            
        prompt = """Analyze this desktop screenshot. 
Identify the PRECOMINANT active window or the overall state of the screen.

Output your analysis in JSON format:
{
  "category": "browser|terminal|file_explorer|desktop|native_app|dialog|code_editor|game|unknown",
  "main_app": "e.g. Chrome, Notepad, Terminal",
  "description": "Short description of what is visible",
  "has_url_bar": true/false,
  "confidence": 0.0-1.0
}"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{screenshot_b64}",
                                },
                            },
                        ],
                    }
                ],
                max_tokens=300,
                response_format={"type": "json_object"}
            )
            
            result = response.choices[0].message.content
            return eval(result) if isinstance(result, str) else result
            
        except Exception as e:
            print(f"[VISION] Classification failed: {e}")
            return {
                "category": "unknown",
                "description": f"Error: {str(e)}",
                "confidence": 0.0
            }

if __name__ == "__main__":
    # Test stub
    vc = VisionClassifier()
    # print(vc.classify_scene("..."))
    print("VisionClassifier initialized.")
