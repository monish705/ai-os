"""Input capture package - Eyes and Hands for the AI"""
from .screen import ScreenCapture
from .mouse import MouseController
from .keyboard import KeyboardController
from .terminal import TerminalSession
from .browser import BrowserController
from .fs_watcher import FileSystemWatcher
from .window_manager import WindowManager

__all__ = [
    'ScreenCapture',
    'MouseController',
    'KeyboardController',
    'TerminalSession',
    'BrowserController',
    'FileSystemWatcher',
    'WindowManager'
]
