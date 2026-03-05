#!/usr/bin/env python3
"""
Test the hybrid architecture with Flask project goal
With EXPLICIT action type guidance to help model selection
"""
import os
import sys
sys.path.insert(0, '/home/ubuntu/ai-os')

from dotenv import load_dotenv
load_dotenv('/home/ubuntu/ai-os/.env')

from models.two_stream_caller import TwoStreamModelCaller
from execution.action_router import ActionRouter
from control.logging_config import log_thinking, log_execution, get_thinking_log_path

# Initialize
caller = TwoStreamModelCaller('llama-3.1-8b-instant', 'executor')
router = ActionRouter()

# The test goal
goal = "Set up Python project in mydir with Flask API"

print("=" * 60)
print(f"TEST GOAL: {goal}")
print(f"Thinking log: {get_thinking_log_path()}")
print("=" * 60)

# Step 1: Create mydir - use dir_create
print("\n[Step 1] Creating directory...")
step1 = """Create directory /home/ubuntu/ai-os/mydir
USE ACTION TYPE: dir_create
PARAMS: {"path": "/home/ubuntu/ai-os/mydir"}"""
result = caller.call(goal, step1)
log_thinking("Step 1", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 2: Create venv - use command_run
print("\n[Step 2] Creating virtual environment...")
step2 = """Create Python virtual environment
USE ACTION TYPE: command_run  
PARAMS: {"command": "python3 -m venv /home/ubuntu/ai-os/mydir/venv", "timeout": 60}"""
result = caller.call(goal, step2)
log_thinking("Step 2", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 3: Write Flask app.py - use file_write
flask_code = """from flask import Flask

app = Flask(__name__)

@app.route("/")
def hello():
    return "Hello World from AI-OS!"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
"""

print("\n[Step 3] Writing Flask app...")
# Escape for JSON embedding
escaped_code = flask_code.replace('\n', '\\n').replace('"', '\\"')
step3 = f'''Write Flask application file
USE ACTION TYPE: file_write
PARAMS: {{"path": "/home/ubuntu/ai-os/mydir/app.py", "content": "{escaped_code}", "append": false}}'''
result = caller.call(goal, step3)
log_thinking("Step 3", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Verification
print("\n" + "=" * 60)
print("VERIFICATION")
print("=" * 60)
print("\nFiles in mydir:")
os.system("ls -la /home/ubuntu/ai-os/mydir/ 2>/dev/null || echo 'mydir not found'")
print("\napp.py contents:")
os.system("cat /home/ubuntu/ai-os/mydir/app.py 2>/dev/null || echo 'app.py not found'")
print("\nThinking log:", get_thinking_log_path())
print("\n[TEST COMPLETE]")
