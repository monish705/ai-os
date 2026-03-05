"""Layer 1 - Input Capture: Window management via xdotool"""
import subprocess
import time


class WindowManager:
    """Window management controls for focus, minimize, maximize"""
    
    def __init__(self, display=":0"):
        self.env = {"DISPLAY": display}

    def _run(self, args):
        """Execute xdotool command"""
        result = subprocess.run(
            ["xdotool"] + args,
            env=self.env,
            capture_output=True,
            text=True
        )
        return result.stdout.strip()

    def get_active_window(self) -> str:
        """Get ID of currently active window"""
        return self._run(["getactivewindow"])

    def get_window_name(self, window_id: str) -> str:
        """Get name/title of window"""
        return self._run(["getwindowname", window_id])

    def focus_window(self, window_id: str):
        """Bring window to front and give it focus"""
        self._run(["windowactivate", window_id])
        time.sleep(0.1)  # Small delay for focus to take effect

    def find_window_by_name(self, name: str) -> list:
        """
        Find windows by name/title
        
        Args:
            name: Window title to search for
            
        Returns:
            List of window IDs matching the name
        """
        result = self._run(["search", "--name", name])
        if result:
            return result.split('\n')
        return []

    def find_window_by_class(self, class_name: str) -> list:
        """
        Find windows by class name
        
        Args:
            class_name: Window class to search for (e.g., "firefox", "chromium")
            
        Returns:
            List of window IDs matching the class
        """
        result = self._run(["search", "--class", class_name])
        if result:
            return result.split('\n')
        return []

    def minimize_window(self, window_id: str):
        """Minimize window"""
        self._run(["windowminimize", window_id])

    def maximize_window(self, window_id: str):
        """Maximize window"""
        # First unminimize if needed
        self._run(["windowactivate", window_id])
        # Then maximize
        self._run(["windowsize", window_id, "100%", "100%"])

    def close_window(self, window_id: str):
        """Close window gracefully"""
        self._run(["windowclose", window_id])

    def kill_window(self, window_id: str):
        """Force kill window"""
        self._run(["windowkill", window_id])

    def move_window(self, window_id: str, x: int, y: int):
        """Move window to specific position"""
        self._run(["windowmove", window_id, str(x), str(y)])

    def resize_window(self, window_id: str, width: int, height: int):
        """Resize window"""
        self._run(["windowsize", window_id, str(width), str(height)])

    def get_all_windows(self) -> list:
        """Get all window IDs"""
        result = self._run(["search", "--onlyvisible", "--class", ""])
        if result:
            return result.split('\n')
        return []

    def ensure_window_focus(self, window_name: str) -> bool:
        """
        Ensure a specific window has focus before typing/clicking
        
        Args:
            window_name: Name of window to focus
            
        Returns:
            True if window was found and focused, False otherwise
        """
        windows = self.find_window_by_name(window_name)
        if windows:
            self.focus_window(windows[0])
            return True
        return False

    def safe_focus_and_type(self, window_name: str, text: str, keyboard_controller) -> bool:
        """
        Safely focus window and type (prevents typing into wrong window)
        
        Args:
            window_name: Window to focus
            text: Text to type
            keyboard_controller: KeyboardController instance
            
        Returns:
            True if successful, False if window not found
        """
        if self.ensure_window_focus(window_name):
            time.sleep(0.2)  # Extra delay to ensure focus
            keyboard_controller.type_text(text)
            return True
        return False
