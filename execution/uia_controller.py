"""
UIA Controller - Windows Native App Precision

Uses pywinauto to interact with UI elements as objects rather than coordinates.
"""

import time
from typing import Dict, Any, List, Optional

try:
    from pywinauto import Desktop, Application
    from pywinauto.keyboard import send_keys
    UIA_AVAILABLE = True
except ImportError:
    UIA_AVAILABLE = False

class UIAController:
    """
    Handles native Windows UI interaction using the UIA backend.
    """
    
    def __init__(self):
        if not UIA_AVAILABLE:
            print("[UIA] Warning: pywinauto not installed")
            
    def get_visible_elements(self) -> List[Dict[str, Any]]:
        """Scans the active window for interactable elements"""
        if not UIA_AVAILABLE: return []
        
        try:
            top_window = Desktop(backend="uia").top_window()
            elements = []
            
            # Simple recursive scan of buttons and edit boxes
            for child in top_window.descendants():
                try:
                    control_type = child.element_info.control_type
                    if control_type in ["Button", "Edit", "MenuItem", "ListItem"]:
                        elements.append({
                            "name": child.window_text(),
                            "type": control_type,
                            "rect": child.rectangle(), # (L, T, R, B)
                            "id": child.element_info.automation_id
                        })
                except:
                    continue
            return elements
        except Exception as e:
            print(f"[UIA] Scan error: {e}")
            return []

    def click_element(self, name: str = None, selector: str = None) -> bool:
        """Clicks an element by name or automation ID"""
        if not UIA_AVAILABLE: return False
        
        try:
            top_window = Desktop(backend="uia").top_window()
            if name:
                child = top_window.child_window(title=name, control_type="Button")
            elif selector:
                child = top_window.child_window(auto_id=selector)
            else:
                return False
                
            child.click_input()
            return True
        except Exception as e:
            print(f"[UIA] Click failed: {e}")
            return False

    def type_text(self, text: str, name: str = None) -> bool:
        """Types text into an edit field"""
        if not UIA_AVAILABLE: return False
        
        try:
            top_window = Desktop(backend="uia").top_window()
            if name:
                child = top_window.child_window(title=name, control_type="Edit")
                child.set_focus()
                child.type_keys(text, with_spaces=True)
            else:
                send_keys(text)
            return True
        except Exception as e:
            print(f"[UIA] Type failed: {e}")
            return False

if __name__ == "__main__":
    uia = UIAController()
    print("Scanning active window...")
    for el in uia.get_visible_elements()[:5]:
        print(f" - Found {el['type']}: {el['name']}")
