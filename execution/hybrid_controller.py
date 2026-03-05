"""
Multi-Lane Hybrid Controller v2 - Tiered Computer Control

Priority:
1. Native CLI (Handled by ActionRouter)
2. COM/API (Handled by ActionRouter)
3. UIA (Structured UI elements)
4. Vision (Universal Fallback - Screenshot-to-Pixel)
"""

import os
import time
import pyautogui
from typing import Dict, Any, Optional
from execution.uia_controller import UIAController
from execution.vision_controller import VisionController

class HybridController:
    """
    Orchestrates multiple execution lanes based on tiered priority.
    """
    def __init__(self, browser_manager=None):
        self.browser = browser_manager
        self.uia = UIAController()
        self.vision = VisionController()
        
    def execute_gui_action(self, action_type: str, params: Dict[str, Any], screenshot_b64: Optional[str] = None) -> Dict[str, Any]:
        """
        Routes a GUI action through the most reliable lane available.
        """
        # Lane 1: Playwright (If in browser context)
        # Note: Handled by ActionRouter's direct browser methods usually, 
        # but we can detect it if needed.
        
        # Lane 2: UIA (Structured Native App)
        # If we have a 'label' or 'target_name', we try UIA first
        target_name = params.get("label") or params.get("name")
        if target_name:
            print(f"[HYBRID] Attempting UIA lane for '{target_name}'")
            if action_type == "click":
                if self.uia.click_element(name=target_name):
                    return {"status": "success", "engine": "uia", "output": f"Clicked {target_name} via UIA"}
            elif action_type == "type":
                if self.uia.type_text(params.get("text"), name=target_name):
                    return {"status": "success", "engine": "uia", "output": f"Typed in {target_name} via UIA"}

        # Lane 3: Vision (Universal Fallback)
        # If UIA failed or we only have a description
        if screenshot_b64 and (params.get("description") or target_name):
            desc = params.get("description") or target_name
            print(f"[HYBRID] Attempting Vision lane for '{desc}'")
            res = self.vision.execute_click(screenshot_b64, desc)
            if res["status"] == "success":
                x, y = res["x"], res["y"]
                pyautogui.click(x, y)
                return {"status": "success", "engine": "vision", "output": f"Clicked {desc} at ({x}, {y}) via Vision", "thinking": res.get("thinking")}

        # Lane 4: PyAutoGUI (Hard Coordinates)
        # If we have x, y coordinates as a last-resort direct command
        if "x" in params and "y" in params:
            print(f"[HYBRID] Falling back to PyAutoGUI lane at ({params['x']}, {params['y']})")
            if action_type == "click":
                pyautogui.click(params["x"], params["y"])
            elif action_type == "type":
                pyautogui.write(params["text"])
            return {"status": "success", "engine": "pyautogui", "output": f"Executed via PyAutoGUI at coords"}

        return {"status": "failed", "error": "No viable execution lane found for action"}
