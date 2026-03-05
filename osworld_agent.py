"""
AI-OS Remote Agent for OSWorld

This is the OSWorld-compatible wrapper that calls our AI-OS server.
Drop this file into OSWorld/mm_agents/ and use --model aios

Architecture:
    OSWorld  ->  RemoteAIOS (this file)  ->  HTTP  ->  agent_server.py  ->  Full AI-OS
"""

import requests
import base64
from io import BytesIO
from typing import Dict, Any, Optional

# OSWorld base agent
try:
    from mm_agents.agent import BaseAgent
except ImportError:
    # Fallback if running standalone
    class BaseAgent:
        def reset(self, instruction: str): pass
        def predict(self, instruction: str, obs: dict) -> str: pass


class RemoteAIOS(BaseAgent):
    """
    OSWorld agent that calls our full AI-OS through HTTP API.
    
    This preserves ALL of our AI-OS functionality:
    - Memory system
    - Policy engine
    - Critic verification
    - Snapshot/rollback
    - Multi-modal vision
    
    We just wrap it as an API endpoint.
    """
    
    def __init__(self, api_url: str = "http://localhost:8000"):
        """
        Args:
            api_url: URL where agent_server.py is running
        """
        self.api_url = api_url
        self.step_count = 0
        self.instruction = ""
        
        # Verify server is reachable
        try:
            response = requests.get(f"{self.api_url}/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Connected to AI-OS Agent Server v{data.get('version', '?')}")
            else:
                print(f"⚠️ Server responded with status {response.status_code}")
        except requests.exceptions.ConnectionError:
            print("❌ AI-OS Agent Server is not running!")
            print(f"   Start it with: python agent_server.py")
            print(f"   Expected at: {self.api_url}")
    
    def reset(self, instruction: str):
        """
        Called by OSWorld when a new task starts.
        We forward this to our agent server.
        """
        self.instruction = instruction
        self.step_count = 0
        
        try:
            response = requests.post(
                f"{self.api_url}/reset",
                json={"instruction": instruction},
                timeout=30
            )
            if response.status_code == 200:
                print(f"🎯 Task started: {instruction[:100]}...")
            else:
                print(f"❌ Reset failed: {response.status_code}")
        except Exception as e:
            print(f"❌ Reset error: {e}")
    
    def predict(self, instruction: str, obs: Dict[str, Any]) -> str:
        """
        Called by OSWorld each step.
        
        Args:
            instruction: The task description
            obs: Dictionary containing:
                - 'screenshot': PIL Image of current screen
                - 'accessibility_tree': Optional a11y tree (if available)
        
        Returns:
            Python code to execute (typically pyautogui command)
        """
        self.step_count += 1
        
        # 1. Convert PIL Image to base64
        screenshot = obs.get('screenshot')
        if screenshot is None:
            return "print('No screenshot provided')"
        
        buffered = BytesIO()
        screenshot.save(buffered, format="PNG")
        img_b64 = base64.b64encode(buffered.getvalue()).decode()
        
        # 2. Call our AI-OS agent server
        payload = {
            "instruction": instruction,
            "screenshot_base64": img_b64,
            "step_count": self.step_count
        }
        
        try:
            response = requests.post(
                f"{self.api_url}/step",
                json=payload,
                timeout=60  # Vision models can take time
            )
            
            if response.status_code == 200:
                data = response.json()
                action_code = data.get("action_code", "pyautogui.sleep(1)")
                print(f"   Step {self.step_count}: {action_code}")
                return action_code
            else:
                print(f"   ❌ Server error: {response.status_code}")
                return "pyautogui.sleep(1)"
                
        except requests.exceptions.Timeout:
            print(f"   ⏱️ Request timed out")
            return "pyautogui.sleep(2)"
        except Exception as e:
            print(f"   ❌ Communication error: {e}")
            return f"print('Error: {e}')"


# ============================================================================
# Registration for OSWorld
# ============================================================================

def get_agent(api_url: str = None) -> RemoteAIOS:
    """Factory function for OSWorld to instantiate our agent"""
    url = api_url or "http://localhost:8000"
    return RemoteAIOS(api_url=url)


# For direct import
Agent = RemoteAIOS


if __name__ == "__main__":
    # Quick test
    print("Testing RemoteAIOS connection...")
    agent = RemoteAIOS()
    agent.reset("Test task: Open the file manager")
    
    # Create a dummy observation
    from PIL import Image
    dummy_screenshot = Image.new("RGB", (1920, 1080), color="gray")
    obs = {"screenshot": dummy_screenshot}
    
    result = agent.predict("Open the file manager", obs)
    print(f"Agent returned: {result}")
