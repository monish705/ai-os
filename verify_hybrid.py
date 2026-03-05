"""
Verification Script v2: Hybrid Control & Scene Intelligence

Testing the integration between SceneClassifier, HybridController, and ActionRouterV3.
"""

import os
import sys
import time
from execution.action_router import ActionRouterV3, ActionType
from control.scene_classifier import SceneClassifier, SceneType
from models.action_schema import MouseClickParams, KeyboardTypeParams

def test_hybrid_flow():
    print("=" * 60)
    print("HYBRID CONTROL VERIFICATION v2")
    print("=" * 60)
    
    router = ActionRouterV3(enable_policy=False)
    
    # Test 1: Typing
    print("\n[TEST 1] Testing Hybrid Typing...")
    params = KeyboardTypeParams(text="Hybrid Architecture Test")
    result = router._exec_keyboard_type(params)
    print(f"Status: {result.get('status')}")
    print(f"Output: {result.get('output')}")
    
    # Test 2: Scene Classification (Direct)
    print("\n[TEST 2] Identifying Current Scene...")
    scene = SceneClassifier.classify()
    print(f"Detected Scene: {scene.name}")
    
    # Test 3: Click
    print("\n[TEST 3] Testing Hybrid Click...")
    click_params = MouseClickParams(x=10, y=10) # Safe corner
    result = router._exec_mouse_click(click_params)
    print(f"Status: {result.get('status')}")
    print(f"Output: {result.get('output')}")

    print("\n✅ Hybrid verification v2 complete!")

if __name__ == "__main__":
    test_hybrid_flow()
