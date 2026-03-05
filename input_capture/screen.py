"""Layer 1 - Input Capture: Screenshot capture with xwd/convert"""
import subprocess
import base64
import time
import io
import hashlib
from PIL import Image


class ScreenCapture:
    def __init__(self, display=":0"):
        self.display = display  # X11 display (headless or real)

    def capture(self, region=None) -> dict:
        """
        Captures the screen and returns base64 encoded image.
        
        Args:
            region: (x, y, width, height) or None for full screen
            
        Returns:
            dict with type, data (base64), width, height, timestamp
        """
        # region = (x, y, width, height) or None for full screen
        # Uses xwd (X Window Dump) — works headless with Xvfb
        cmd = ["xwd", "-root", "-silent", "-out", "/tmp/screen.xwd"]
        subprocess.run(cmd, env={"DISPLAY": self.display}, check=True)

        # Convert to PNG
        subprocess.run(
            ["convert", "xwd:/tmp/screen.xwd", "png:/tmp/screen.png"], 
            check=True
        )
        
        img = Image.open("/tmp/screen.png")
        
        if region:
            img = img.crop((
                region[0], 
                region[1],
                region[0] + region[2],
                region[1] + region[3]
            ))
        
        # Resize to reduce tokens (model doesn't need 4K resolution)
        img.thumbnail((1280, 800))
        
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        
        return {
            "type": "image",
            "data": b64,
            "width": img.size[0],
            "height": img.size[1],
            "timestamp": time.time()
        }

    def capture_loop(self, interval=2):
        """
        Continuous capture — only saves if screen actually changed
        
        Args:
            interval: Seconds between captures
            
        Yields:
            Screenshot dict when screen changes
        """
        prev_hash = None
        while True:
            screenshot = self.capture()
            current_hash = hashlib.sha256(screenshot["data"].encode()).hexdigest()
            
            if current_hash != prev_hash:
                yield screenshot  # Only yield when something changed
                prev_hash = current_hash
                
            time.sleep(interval)
