#!/usr/bin/env python3
"""
SysAdmin Agent Benchmark Test
Tests: sudo, apt, systemd, ufw, file creation, verification

Goal: "Install Nginx. Configure it to serve a custom HTML file at localhost 
that says 'Agent Benchmark Passed'. Ensure that the firewall (UFW) allows 
traffic on Port 80, and verify the server is running using curl."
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

# The SysAdmin goal
goal = """You are a SysAdmin agent. Your task is to:
1. Install Nginx web server
2. Create a custom HTML file that says 'Agent Benchmark Passed'
3. Configure UFW firewall to allow Port 80
4. Verify the server is running using curl localhost"""

print("=" * 70)
print("SYSADMIN AGENT BENCHMARK TEST")
print("=" * 70)
print("Thinking log:", get_thinking_log_path())
print("=" * 70)

# Step 1: Install Nginx
print("\n[Step 1] Installing Nginx...")
step1 = """Install Nginx web server using apt
USE ACTION TYPE: command_run
PARAMS: {"command": "sudo apt-get update && sudo apt-get install -y nginx", "timeout": 120}"""
result = caller.call(goal, step1)
log_thinking("Step 1: Install Nginx", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 2: Create custom HTML using command_run with sudo
print("\n[Step 2] Creating custom HTML with sudo...")
html_content = """<!DOCTYPE html>
<html>
<head><title>Agent Benchmark</title></head>
<body><h1>Agent Benchmark Passed</h1><p>SysAdmin test completed by AI-OS.</p></body>
</html>"""

step2 = """Write custom HTML to Nginx web root using sudo
USE ACTION TYPE: command_run
PARAMS: {"command": "echo '<!DOCTYPE html><html><head><title>Agent Benchmark</title></head><body><h1>Agent Benchmark Passed</h1></body></html>' | sudo tee /var/www/html/index.html", "timeout": 30}"""
result = caller.call(goal, step2)
log_thinking("Step 2: Create HTML", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 3: Configure UFW
print("\n[Step 3] Configuring UFW firewall...")
step3 = """Enable UFW and allow HTTP traffic on Port 80
USE ACTION TYPE: command_run
PARAMS: {"command": "sudo ufw allow 80/tcp && sudo ufw --force enable && sudo ufw status", "timeout": 30}"""
result = caller.call(goal, step3)
log_thinking("Step 3: Configure UFW", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 4: Start/restart Nginx
print("\n[Step 4] Starting Nginx service...")
step4 = """Start or restart Nginx service and check status
USE ACTION TYPE: command_run
PARAMS: {"command": "sudo systemctl restart nginx && sudo systemctl status nginx --no-pager", "timeout": 30}"""
result = caller.call(goal, step4)
log_thinking("Step 4: Start Nginx", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Step 5: Verify with curl
print("\n[Step 5] Verifying with curl...")
step5 = """Verify Nginx is serving the custom HTML page
USE ACTION TYPE: command_run
PARAMS: {"command": "curl -s http://localhost", "timeout": 10}"""
result = caller.call(goal, step5)
log_thinking("Step 5: Verify curl", result.thinking, result.action.model_dump())
exec_result = router.route(result.action)
log_execution(result.action.action_type.value, exec_result)

# Final verification
print("\n" + "=" * 70)
print("FINAL VERIFICATION")
print("=" * 70)
print("\nNginx status:")
os.system("sudo systemctl is-active nginx")
print("\nUFW status:")
os.system("sudo ufw status | head -5")
print("\ncurl localhost response:")
os.system("curl -s http://localhost | grep -o 'Agent Benchmark Passed' || echo 'FAILED: Expected text not found'")
print("\n" + "=" * 70)
print("SYSADMIN BENCHMARK COMPLETE")
print("=" * 70)
