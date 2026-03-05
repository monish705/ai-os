"""
Multi-Lane Hybrid Control Walkthrough

Architecture:
1. Native Terminal (CLI) - Managed via ActionRouter
2. Programmatic (API/COM) - Managed via ActionRouter (File Tools)
3. Structured UI (UIA) - Managed via HybridController + UIAController
4. Visual Fallback (Vision) - Managed via HybridController + VisionController

Key Changes:
- ActionRouterV3 now captures screenshots automatically if a Vision fallback is required.
- Action Schemas support 'label' (UIA) and 'description' (Vision) for GUI actions.
- GaiaExecutor prompt includes instructions for tiered execution.
"""

import os
import sys
import base64
from execution.action_router import ActionRouterV3, ActionType
from models.action_schema import MouseClickParams

def verify_multi_lane():
    print("=" * 60)
    print("MULTI-LANE HYBRID CONTROL VERIFICATION")
    print("=" * 60)
    
    router = ActionRouterV3(enable_policy=False)
    
    # Test: Vision Fallback Lane
    print("\n[TEST] Testing Vision Fallback (Description-based click)...")
    params = MouseClickParams(description="The Start button", button="left")
    
    # Note: This will trigger a screenshot capture and call VisionController
    # Since we are in a real environment, we'll see if it can 'see' the start button.
    result = router._exec_mouse_click(params)
    
    print(f"Result Status: {result['status']}")
    print(f"Output: {result['output']}")
    if "thinking" in result:
        print(f"Vision Thinking: {result['thinking']}")
        
    print("\n[TEST] Testing UIA Lane (Label-based click)...")
    # This might fail if Notepad isn't open, but it tests the routing
    params_uia = MouseClickParams(label="File", button="left")
    result_uia = router._exec_mouse_click(params_uia)
    print(f"UIA Lane Result: {result_uia['output']}")

    print("\n✅ Multi-lane verification script finished.")

if __name__ == "__main__":
    verify_multi_lane()
