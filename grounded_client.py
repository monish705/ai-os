import os
import json
import base64
import asyncio
import websockets
import pyautogui
import logging
from pynput import keyboard
from io import BytesIO
from execution.com_executor import COMExecutor
from execution.uia_executor import UIAExecutor
from execution.bash_executor import BashExecutor
from execution.window_executor import WindowExecutor
from execution.clipboard_executor import ClipboardExecutor
from execution.process_executor import ProcessExecutor
from execution.keyboard_executor import KeyboardExecutor
try:
    from execution.visual_reflex_executor import VisualReflexExecutor
    REFLEX_AVAILABLE = True
except ImportError:
    REFLEX_AVAILABLE = False
from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERVER_URL = "ws://localhost:8000/ws/user_123"

class GroundedClient:
    def __init__(self):
        self.executors = {
            "com": COMExecutor(),
            "uia": UIAExecutor(),
            "bash": BashExecutor(),
            "window": WindowExecutor(),
            "clipboard": ClipboardExecutor(),
            "process": ProcessExecutor(),
            "keyboard": KeyboardExecutor()
        }
        if REFLEX_AVAILABLE:
            self.executors["reflex"] = VisualReflexExecutor()
        self.loop = asyncio.get_event_loop()
        self.task_queue = asyncio.Queue()

    def capture_screenshot(self):
        """Capture screen as base64"""
        screenshot = pyautogui.screenshot()
        buffered = BytesIO()
        screenshot.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()

    def register_executor(self, name: str, executor: Any):
        """Register a new executor dynamically"""
        self.executors[name] = executor
        logger.info(f"Registered executor: {name}")

    async def execute_plan(self, websocket, plan_data):
        plan = plan_data.get("plan", {})
        skill_id = plan_data.get("skill_id")
        tool = plan.get("tool")
        steps = plan.get("plan", [])
        
        if not steps:
            logger.warning("Received empty plan")
            return

        # Take 'before' screenshot
        before = self.capture_screenshot()
        
        step = steps[0] # Executing first step for now
        logger.info(f"Executing tool {tool} with code: {step['code'][:50]}...")
        
        # Resolve executor dynamically
        executor = self.executors.get(tool)
        if not executor:
            logger.error(f"No registered executor for tool {tool}")
            await websocket.send_json({
                "type": "error",
                "message": f"No executor for tool {tool}"
            })
            return

        import time
        start_time = time.time()
        try:
            result = await executor.execute(step["code"])
        except Exception as e:
            result = {"success": False, "error": str(e)}

        duration = int((time.time() - start_time) * 1000)
        
        # Take 'after' screenshot
        after = self.capture_screenshot()
        
        # Send result back
        await websocket.send(json.dumps({
            "type": "result",
            "skill_id": skill_id,
            "task": "User Task", # Should pass original task
            "expected": step.get("verify"),
            "result": {
                "tool": tool,
                "duration_ms": duration,
                "success": result["success"],
                "error": result.get("error")
            },
            "screenshot_before": before,
            "screenshot_after": after
        }))

    async def run_websocket(self):
        async with websockets.connect(SERVER_URL) as websocket:
            logger.info("Connected to grounded server")
            
            # Start listener in background
            asyncio.create_task(self.listen_for_tasks(websocket))
            
            while True:
                message = await websocket.recv()
                data = json.loads(message)
                
                if data.get("type") == "plan":
                    await self.execute_plan(websocket, data)
                elif data.get("type") == "complete":
                    logger.info(f"Task Complete! Success: {data['success']}")
                    print(f"\n[AI-OS] Task Completed: {'SUCCESS' if data['success'] else 'FAILED'}")
                    print(f"[AI-OS] Reasoning: {data['reasoning']}")

    async def listen_for_tasks(self, websocket):
        while True:
            task_desc = await self.task_queue.get()
            screenshot = self.capture_screenshot()
            
            await websocket.send(json.dumps({
                "type": "task",
                "task": task_desc,
                "screenshot": screenshot,
                "context": {"app": "Desktop", "os": "Windows"}
            }))

    def on_activate(self):
        import tkinter as tk
        from tkinter import simpledialog
        
        root = tk.Tk()
        root.withdraw()
        task = simpledialog.askstring("AI-OS", "What should I do?")
        root.destroy()
        
        if task:
            self.loop.call_soon_threadsafe(self.task_queue.put_nowait, task)

    def start_hotkey(self):
        with keyboard.GlobalHotKeys({
            '<ctrl>+<shift>+<space>': self.on_activate
        }) as h:
            logger.info("Hotkey listener active (Ctrl+Shift+Space)")
            asyncio.run(self.run_websocket())

if __name__ == "__main__":
    client = GroundedClient()
    client.start_hotkey()
