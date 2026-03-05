"""Layer 1 - Input Capture: Keyboard control via xdotool + xclip"""
import subprocess
import time


class KeyboardController:
    def __init__(self, display=":0"):
        self.env = {"DISPLAY": display}

    def _run(self, args):
        """Execute xdotool command"""
        subprocess.run(["xdotool"] + args, env=self.env, check=True)

    def _get_clipboard(self) -> str:
        """Get current clipboard content"""
        try:
            proc = subprocess.Popen(
                ["xclip", "-selection", "clipboard", "-o"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=self.env
            )
            stdout, _ = proc.communicate()
            return stdout.decode("utf-8", errors="replace")
        except:
            return ""

    def _set_clipboard(self, text: str):
        """Set clipboard content"""
        proc = subprocess.Popen(
            ["xclip", "-selection", "clipboard"],
            stdin=subprocess.PIPE,
            env=self.env
        )
        proc.communicate(text.encode())

    def type_text(self, text: str, delay: float = 0.02, preserve_clipboard=True):
        """
        Type text reliably using clipboard paste method
        
        Args:
            text: Text to type
            delay: Delay after paste (seconds)
            preserve_clipboard: If True, restore original clipboard after typing
        """
        # Save current clipboard if preservation is enabled
        original_clipboard = None
        if preserve_clipboard:
            original_clipboard = self._get_clipboard()
        
        # Copy text to clipboard and paste
        self._set_clipboard(text)
        self.key_combo("ctrl+v")
        time.sleep(0.05)  # Let paste complete
        
        # Restore original clipboard
        if preserve_clipboard and original_clipboard is not None:
            time.sleep(0.1)  # Small delay to ensure paste completed
            self._set_clipboard(original_clipboard)

    def _copy_to_clipboard(self, text: str):
        """Copy text to X clipboard using xclip (deprecated - use _set_clipboard)"""
        self._set_clipboard(text)

    def key(self, key_name: str):
        """
        Press a single key
        
        Args:
            key_name: "Return", "BackSpace", "Tab", "Escape", etc.
        """
        self._run(["key", key_name])

    def key_combo(self, combo: str):
        """
        Press key combination
        
        Args:
            combo: e.g. "ctrl+c", "ctrl+shift+t", "alt+F4"
        """
        # xdotool uses + for combos, same syntax
        self._run(["key", combo])

    def hold_and_type(self, modifier: str, text: str, preserve_clipboard=True):
        """
        Hold modifier while typing
        
        Args:
            modifier: "shift", "ctrl", "alt"
            text: Text to type while holding
            preserve_clipboard: If True, restore original clipboard
        """
        self._run(["keydown", modifier])
        self.type_text(text, preserve_clipboard=preserve_clipboard)
        self._run(["keyup", modifier])
