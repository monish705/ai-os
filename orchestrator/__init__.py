"""Orchestrator package - Task execution and autonomous loop

Windows-compatible: Only imports Linux-specific modules on Linux.
"""
import platform

# Windows-safe: unified_agent works everywhere
from .unified_agent import AgentOrchestrator, get_orchestrator

__all__ = ['AgentOrchestrator', 'get_orchestrator']

# Linux-only imports (pty, termios not available on Windows)
if platform.system() != "Windows":
    try:
        from .main import Orchestrator
        from .autonomous_loop import AutonomousLoop
        __all__.extend(['Orchestrator', 'AutonomousLoop'])
    except ImportError:
        pass  # These may not work on all Linux systems either
