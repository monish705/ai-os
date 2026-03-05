"""
AI-OS Logging Infrastructure
Separates model thinking from command execution output.

Thinking → logged to file (not visible in terminal)
Execution → visible in terminal
"""
import os
import logging
from datetime import datetime
from pathlib import Path

# Log directory
LOG_DIR = Path("/home/ubuntu/ai-os/logs")
LOG_DIR.mkdir(exist_ok=True)

# === THINKING LOG (model reasoning - not shown in terminal) ===
thinking_logger = logging.getLogger("thinking")
thinking_logger.setLevel(logging.DEBUG)
thinking_handler = logging.FileHandler(LOG_DIR / "thinking.log")
thinking_handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(message)s"
))
thinking_logger.addHandler(thinking_handler)
thinking_logger.propagate = False  # Don't show in terminal

# === EXECUTION LOG (command results - shown in terminal) ===
execution_logger = logging.getLogger("execution")
execution_logger.setLevel(logging.INFO)
# Console handler for terminal visibility
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(message)s"))
execution_logger.addHandler(console_handler)
# Also log to file
exec_file_handler = logging.FileHandler(LOG_DIR / "execution.log")
exec_file_handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(message)s"
))
execution_logger.addHandler(exec_file_handler)
execution_logger.propagate = False


def log_thinking(step: str, thinking: str, action_dict: dict):
    """Log model's reasoning to file only (not visible in terminal)"""
    thinking_logger.info("=" * 60)
    thinking_logger.info(f"STEP: {step}")
    thinking_logger.info("-" * 40)
    thinking_logger.info(f"THINKING:\n{thinking}")
    thinking_logger.info("-" * 40)
    thinking_logger.info(f"ACTION: {action_dict}")
    thinking_logger.info("=" * 60 + "\n")


def log_execution(action_type: str, result: dict):
    """Log command execution to terminal + file"""
    status = result.get("status", "unknown")
    output = result.get("output", "")
    error = result.get("error", "")
    
    if status == "success":
        execution_logger.info(f"✓ {action_type}: {output}")
    else:
        execution_logger.error(f"✗ {action_type}: {error or output or status}")


def get_thinking_log_path() -> str:
    """Get path to thinking log for review"""
    return str(LOG_DIR / "thinking.log")


def get_execution_log_path() -> str:
    """Get path to execution log for review"""
    return str(LOG_DIR / "execution.log")
