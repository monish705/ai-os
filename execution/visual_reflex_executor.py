import logging
import pyautogui
import base64
from io import BytesIO
from control.visual_reflex import VisualReflex
from typing import Dict, Any

logger = logging.getLogger(__name__)

class VisualReflexExecutor:
    def __init__(self):
        self.reflex = VisualReflex()

    async def execute(self, code: str) -> Dict[str, Any]:
        """
        Execute visual reflex code.
        Example: 
        results = executor.find_text("Login")
        if results: pyautogui.click(results[0]['center'])
        """
        # We wrap the capture for the code
        screenshot = pyautogui.screenshot()
        import cv2
        import numpy as np
        # Convert PIL to CV2
        image_np = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

        namespace = {
            "reflex": self.reflex,
            "image": image_np,
            "pyautogui": pyautogui,
            "output": None,
            "__builtins__": __builtins__
        }
        
        try:
            from models.action_schema import StructuredResult, ErrorDetails
            
            # We allow the model to write complex logic using 'reflex' and 'image'
            exec(code, namespace)
            
            # Capture what happened
            output = namespace.get("output", "Reflex operation successful")
            
            return StructuredResult(
                success=True,
                output=str(output),
                evidence={"visual_context_captured": True}
            ).to_dict()
            
        except Exception as e:
            logger.error(f"VisualReflex Error: {e}")
            from models.action_schema import StructuredResult, ErrorDetails
            return StructuredResult(
                success=False,
                error=ErrorDetails(type="VisualReflexError", details=str(e))
            ).to_dict()
