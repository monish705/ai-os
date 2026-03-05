"""
Scene Classifier - Context Awareness for Hybrid Control

Categorizes the current screen state to determine the best execution engine:
- BROWSER: Playwright (Resilient, DOM-based)
- DESKTOP: PyAutoGUI (Absolute coordinates)
- NATIVE_APP: UIA (Windows UI Automation)
- FILE_EXPLORER: UIA-specialized
"""

import os
import pyautogui
from enum import Enum
from typing import Dict, Any
from control.vision_classifier import VisionClassifier, SceneCategory

class SceneType(Enum):
    BROWSER = "browser"
    TERMINAL = "terminal"
    DESKTOP = "desktop"
    NATIVE_APP = "native_app"
    FILE_EXPLORER = "file_explorer"
    DIALOG = "dialog"
    CODE_EDITOR = "code_editor"
    GAME = "game"
    UNKNOWN = "unknown"

class SceneClassifier:
    """
    Multimodal scene classification:
    - Metadata Layer: pywinauto (Fast, precise)
    - Vision Layer: Llama-3.2-Vision (Semantic, deep understanding)
    """
    
    def __init__(self):
        self.vision = VisionClassifier()

    def classify(self, screenshot_b64: str = None) -> SceneType:
        """
        Classify the current scene.
        In a real-world scenario, this might use a lightweight CNN or 
        advanced pixel heuristics. For v1, we use window metadata.
        """
        try:
            import pywinauto
            from pywinauto import Desktop
        except ImportError:
            return SceneType.UNKNOWN

        try:
            # 1. Get the foreground window safely
            desktop = Desktop(backend="uia")
            all_windows = desktop.windows()
            
            if not all_windows:
                return SceneType.DESKTOP
                
            try:
                active_window = desktop.top_window()
            except:
                # If top_window fails, just pick the first visible window or assume desktop
                active_window = all_windows[0] if all_windows else None
            
            if not active_window:
                return SceneType.DESKTOP
            
            title = active_window.window_text().lower()
            element_info = active_window.element_info
            class_name = element_info.class_name if hasattr(element_info, "class_name") else ""
            
            # Heuristics
            # Browser Detection
            if any(b in title for b in ["chrome", "firefox", "edge", "opera", "browser"]):
                return SceneType.BROWSER
            
            # File Explorer Detection
            if "explorer" in class_name.lower() or "file explorer" in title:
                return SceneType.FILE_EXPLORER
            
            # Code Editor
            if any(e in title for e in ["visual studio code", "vscode", "sublime", "pycharm"]):
                return SceneType.CODE_EDITOR
            
            # Terminal
            if any(t in title for t in ["terminal", "powershell", "cmd", "bash"]):
                return SceneType.TERMINAL
                
            # Modal/Dialog Detection
            if active_window.element_info.control_type == "Window" and any(k in title for k in ["save", "open", "alert", "error"]):
                return SceneType.DIALOG
                
            # General Native App
            if class_name and class_name != "WorkerW": 
                return SceneType.NATIVE_APP
            
            # 2. Vision Deep Scan (If heuristics are generic or screenshot provided)
            if screenshot_b64:
                vision_result = self.vision.classify_scene(screenshot_b64)
                cat = vision_result.get("category", "unknown")
                try:
                    return SceneType(cat)
                except ValueError:
                    pass

            return SceneType.DESKTOP
            
        except Exception as e:
            print(f"[CLASSIFIER] Error: {e}")
            return SceneType.DESKTOP

    def classify_with_vision(self, screenshot_b64: str) -> Dict[str, Any]:
        """Returns the full vision analysis for the executor's prompt context"""
        return self.vision.classify_scene(screenshot_b64)

if __name__ == "__main__":
    # Test classification
    sc = SceneClassifier()
    print(f"Current Scene: {sc.classify().value}")
