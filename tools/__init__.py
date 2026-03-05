"""
AI-OS Tools Package
Hybrid architecture components for improved performance and reliability.

Components:
- ScreenshotCompressor: 10x bandwidth reduction via JPEG compression
- ResponseProcessor: 80% token reduction via truncation
- FileTools: Reliable file ops without terminal
"""

from .screenshot_compressor import ScreenshotCompressor, compress_screenshot
from .response_processor import ResponseProcessor, prepare_for_ai, prepare_for_frontend
from .file_tools import FileTools, read_file, write_file, edit_file

__all__ = [
    # Screenshot compression
    "ScreenshotCompressor",
    "compress_screenshot",
    # Response processing
    "ResponseProcessor",
    "prepare_for_ai",
    "prepare_for_frontend",
    # File tools
    "FileTools",
    "read_file",
    "write_file",
    "edit_file",
]
