"""Layer 1 - Input Capture: Mouse control via xdotool"""
import subprocess


class MouseController:
    def __init__(self, display=":0"):
        self.display = display
        self.env = {"DISPLAY": display}

    def _run(self, args):
        """Execute xdotool command"""
        subprocess.run(["xdotool"] + args, env=self.env, check=True)

    def move(self, x: int, y: int):
        """Move mouse to absolute coordinates"""
        self._run(["mousemove", str(x), str(y)])

    def click(self, x: int, y: int, button: int = 1, clicks: int = 1):
        """
        Click at coordinates
        
        Args:
            x, y: Coordinates
            button: 1=left, 2=middle, 3=right
            clicks: Number of clicks
        """
        self._run(["mousemove", str(x), str(y)])
        for _ in range(clicks):
            self._run(["mousedown", str(button)])
            self._run(["mouseup", str(button)])

    def double_click(self, x: int, y: int):
        """Double click at coordinates"""
        self.click(x, y, clicks=2)

    def drag(self, x1: int, y1: int, x2: int, y2: int):
        """Drag from (x1, y1) to (x2, y2)"""
        self._run(["mousemove", str(x1), str(y1)])
        self._run(["mousedown", "1"])
        self._run(["mousemove", "--delay", "50", str(x2), str(y2)])
        self._run(["mouseup", "1"])

    def scroll(self, x: int, y: int, direction: str = "up", amount: int = 3):
        """
        Scroll at coordinates
        
        Args:
            x, y: Coordinates
            direction: "up" or "down"
            amount: Number of scroll steps
        """
        # button 4 = scroll up, 5 = scroll down
        btn = "4" if direction == "up" else "5"
        self._run(["mousemove", str(x), str(y)])
        for _ in range(amount):
            self._run(["click", btn])
