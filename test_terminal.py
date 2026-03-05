#!/usr/bin/env python3
"""Test the TerminalSession"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from input_capture.terminal import TerminalSession

print("Creating TerminalSession...")
t = TerminalSession()

print("Running 'echo hello'...")
result = t.run_command("echo hello", timeout=5)
print(f"Result: {result}")

print("Running 'mkdir -p /home/ubuntu/ai-os/test_dir'...")
result2 = t.run_command("mkdir -p /home/ubuntu/ai-os/test_dir", timeout=5)
print(f"Result: {result2}")

print("Checking if dir exists...")
result3 = t.run_command("ls -la /home/ubuntu/ai-os/test_dir", timeout=5)
print(f"Result: {result3}")

t.close()
print("Done!")
