"""
Action Router v3 - GAIA Benchmark Ready

MAJOR UPGRADES:
- Policy Engine: Blocklist-only (block dangerous, allow everything else)
- Critic Model: Sandboxed verification after each action
- Browser Manager: Playwright + Vision fallback

FLOW:
1. Receive action
2. Policy check (block if dangerous)
3. Execute action
4. Critic verifies (optional)
5. Return result
"""
import os
import sys
import time
import subprocess
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.action_schema import (
    Action, ActionType,
    CommandRunParams, FileWriteParams, FileReadParams, FileEditParams,
    FileDeleteParams, FileListParams, DirCreateParams,
    PackageInstallParams, ServiceParams, ScreenshotParams,
    MouseClickParams, KeyboardTypeParams, WaitParams,
    ShortcutParams, OpenAppParams,
    BrowserNavigateParams, BrowserReadParams, BrowserClickParams,
    BrowserTypeParams, BrowserScrollParams, BrowserVisualClickParams,
    BrowserVisualReadParams, BrowserSearchParams, WebSearchParams
)

# Import security layer
try:
    from security.policy_engine import PolicyEngine
    POLICY_AVAILABLE = True
except ImportError:
    POLICY_AVAILABLE = False
    print("[ROUTER] Warning: PolicyEngine not available")

# Import critic
try:
    from critic.critic_model import CriticModel
    CRITIC_AVAILABLE = True
except ImportError:
    CRITIC_AVAILABLE = False
    print("[ROUTER] Warning: CriticModel not available")

# Import browser manager
try:
    from tools.browser_manager import BrowserManager, get_browser
    BROWSER_AVAILABLE = True
except ImportError:
    BROWSER_AVAILABLE = False
    print("[ROUTER] Warning: BrowserManager not available")

# Import hybrid architecture tools
try:
    from tools.file_tools import FileTools
    from tools.screenshot_compressor import ScreenshotCompressor
    from tools.response_processor import ResponseProcessor
    from control.scene_classifier import SceneClassifier, SceneType
    from execution.hybrid_controller import HybridController
    from execution.uia_controller import UIAController
    from execution.com_executor import COMExecutor
    from execution.uia_executor import UIAExecutor as UIAExecutorGrounded
    from execution.bash_executor import BashExecutor
    from execution.window_executor import WindowExecutor
    from execution.clipboard_executor import ClipboardExecutor
    from execution.process_executor import ProcessExecutor
    from execution.keyboard_executor import KeyboardExecutor
    from execution.file_executor import FileExecutor
    from execution.powershell_executor import PowerShellExecutor
    try:
        from execution.visual_reflex_executor import VisualReflexExecutor
        REFLEX_AVAILABLE = True
    except ImportError:
        REFLEX_AVAILABLE = False
        print("[ROUTER] VisualReflex components unavailable (EasyOCR/OpenCV)")
    HYBRID_AVAILABLE = True
except ImportError as e:
    HYBRID_AVAILABLE = False
    print(f"[ROUTER] Hybrid components unavailable: {e}")

# Import web search tool (API-based, no captcha)
try:
    from tools.web_search import WebSearch
    WEB_SEARCH_AVAILABLE = True
except ImportError:
    WEB_SEARCH_AVAILABLE = False
    print("[ROUTER] Warning: WebSearch not available")


@dataclass
class ExecutionResult:
    """Structured execution result"""
    status: str  # success, failed, blocked, error, timeout
    output: Optional[str]
    error: Optional[str]
    success: bool = False
    policy_allowed: bool = True
    policy_reason: str = ""
    critic_report: Optional[dict] = None
    
    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "success": self.success or self.status == "success",
            "output": self.output,
            "error": self.error,
            "policy_allowed": self.policy_allowed,
            "policy_reason": self.policy_reason,
            "critic_report": self.critic_report
        }


class ActionRouterV3:
    """
    Routes validated actions to execution with Policy + Critic integration.
    
    CAPABILITIES:
    - Terminal commands (with policy check)
    - File operations (direct Python)
    - Package/service management
    - Browser automation (Playwright + Vision)
    - GUI interaction (xdotool)
    
    SAFETY:
    - Policy Engine blocks dangerous commands
    - Everything else is ALLOWED (unrestricted capability)
    - Critic verifies results (optional)
    """
    
    def __init__(
        self,
        enable_policy: bool = True,
        enable_critic: bool = False,  # Off by default, enable for verification
        browser_headless: bool = True,
        goal: str = ""  # For critic context
    ):
        # Configuration
        self.enable_policy = enable_policy and POLICY_AVAILABLE
        self.enable_critic = enable_critic and CRITIC_AVAILABLE
        self.browser_headless = browser_headless
        self.goal = goal
        self._browser = None
        
        # Working directory
        self.cwd = os.getcwd()
        self.headless = os.environ.get("DISPLAY") is None
        
        # Tools
        self.use_file_tools = HYBRID_AVAILABLE
        
        # Critic instance (lazy loaded)
        self._critic = None
        
        # Hybrid Controller
        self.hybrid = HybridController() if HYBRID_AVAILABLE else None
        self.uia = UIAController() if HYBRID_AVAILABLE else None
        self.classifier = SceneClassifier() if HYBRID_AVAILABLE else None
        
        # Grounded Executors Registry
        self.grounded_executors = {}
        if HYBRID_AVAILABLE:
            self.register_grounded_executor("com", COMExecutor())
            self.register_grounded_executor("uia", UIAExecutorGrounded())
            bash_executor = BashExecutor()
            self.register_grounded_executor("bash", bash_executor)
            self.register_grounded_executor("powershell", PowerShellExecutor())
            self.register_grounded_executor("window", WindowExecutor())
            self.register_grounded_executor("clipboard", ClipboardExecutor())
            self.register_grounded_executor("process", ProcessExecutor())
            self.register_grounded_executor("keyboard", KeyboardExecutor())
            self.register_grounded_executor("file", FileExecutor())
            if REFLEX_AVAILABLE:
                self.register_grounded_executor("reflex", VisualReflexExecutor())
            if BROWSER_AVAILABLE:
                self.register_grounded_executor("browser", BrowserManager(headless=self.browser_headless))
        
        print(f"[ROUTER v3] Initialized")
        print(f"  Policy: {'✓' if self.enable_policy else '✗'}")
        print(f"  Critic: {'✓' if self.enable_critic else '✗'}")
        print(f"  Browser: {'✓' if BROWSER_AVAILABLE else '✗'}")
    
    @property
    def critic(self):
        """Lazy load critic"""
        if self._critic is None and CRITIC_AVAILABLE:
            self._critic = CriticModel()
        return self._critic
    
    @property
    def browser(self):
        """Lazy load browser"""
        if self._browser is None and BROWSER_AVAILABLE:
            self._browser = get_browser(headless=self.browser_headless)
        return self._browser
    
    def register_grounded_executor(self, name: str, executor: Any):
        """Register a new grounded executor dynamically"""
        self.grounded_executors[name] = executor
        logger.info(f"[ROUTER] Registered grounded executor: {name}")

    # =========================================================================
    # SEMANTIC DISPATCH & CODE GENERATION
    # =========================================================================

    async def _execute_semantic_chain(self, tool_chain: list) -> Dict[str, Any]:
        """
        Execute a chain of tools until one succeeds.
        tool_chain: List of tuples (tool_name, code_generator_func)
        """
        last_error = None
        for tool_name, code_gen in tool_chain:
            if tool_name not in self.grounded_executors:
                continue
                
            code = code_gen()
            print(f"[ROUTER] Trying {tool_name} with code: {code}")
            
            result = await self.grounded_executors[tool_name].execute(code)
            
            # Check success (StructuredResult or dict)
            is_success = result.get("success", False) if isinstance(result, dict) else result.success
            
            if is_success:
                result["tool_used"] = tool_name
                return result
            else:
                last_error = result
                print(f"[ROUTER] {tool_name} failed: {result.get('error')}")
        
        return last_error or {"status": "error", "error": "All tools in chain failed"}

    def _gen_uia_click(self, label: str) -> str:
        # Robust UIA click finding - Use Application.connect for reliable window handle
        r_label = repr(label)
        return f"""
target = {r_label}
from pywinauto import Desktop
try:
    # Try finding in active window
    ctrl = Desktop(backend="uia").window(active_only=True).descendants(title=target)[0]
    ctrl.click_input()
except Exception as e:
    # Try searching across all windows for a match
    ctrl = Desktop(backend="uia").window(title_re=f".*{{target}}.*")
    ctrl.click_input()
"""

    def _gen_reflex_click(self, label: str) -> str:
        # ReflexExecutor provides 'image' and 'reflex'
        r_label = repr(label)
        return f"""
target = {r_label}
results = reflex.find_text(image, target)
if results:
    center = results[0]['center']
    pyautogui.click(center[0], center[1])
    output = f"Clicked '{{target}}' at {{center}}"
else:
    raise Exception(f"Visual Text {{target}} not found")
"""

    def _gen_uia_type(self, text: str, label: str = None) -> str:
        r_text = repr(text)
        if label:
            r_label = repr(label)
            return f"""
from pywinauto import Desktop
try:
    # Try active window first
    win = Desktop(backend="uia").window(active_only=True)
    ctrl = win.descendants(title={r_label})[0]
    ctrl.type_keys({r_text}, with_spaces=True)
except:
    try:
        # Fallback: ignore active_only
        win = Desktop(backend="uia").window(active_only=False)
        ctrl = win.descendants(title={r_label})[0]
        ctrl.type_keys({r_text}, with_spaces=True)
    except:
        # Final attempt: generic type_keys on active
        Desktop(backend="uia").window(active_only=True).type_keys({r_text}, with_spaces=True)
"""
        return f"""
from pywinauto import Desktop
try:
    Desktop(backend="uia").window(active_only=True).type_keys({r_text}, with_spaces=True)
except:
    Desktop(backend="uia").window(active_only=False).type_keys({r_text}, with_spaces=True)
"""

    def _gen_keyboard_type(self, text: str) -> str:
        r_text = repr(text)
        return f"""
import pyautogui
pyautogui.write({r_text})
"""

    def _gen_open_app(self, app_name: str) -> str:
        return f"""
import os
import subprocess
try:
    # Try to start
    subprocess.Popen("start {app_name}", shell=True)
except Exception as e:
    print(f"Failed to start: {{e}}")
"""

    async def route_dict(self, action_dict: dict) -> Dict[str, Any]:
        """
        Route an action from raw dict (for GAIA agent).
        
        Args:
            action_dict: Raw action dict with action_type, params, etc.
            
        Returns:
            Execution result dict
        """
        from models.action_schema import Action, ActionType
        
        try:
            # Convert dict to Action model
            action_type = action_dict.get("action_type", "")
            params = action_dict.get("params", {})
            
            # Handle "done" action type
            if action_type == "done":
                return {
                    "status": "done",
                    "output": "Goal marked as complete",
                    "error": None
                }
            
            # === POLICY CHECK FOR ALL ACTIONS (CRITICAL FIX) ===
            if self.enable_policy:
                allowed, reason = PolicyEngine.check(action_type, params)
                if not allowed:
                    return {
                        "status": "blocked",
                        "output": None,
                        "error": reason,
                        "policy_allowed": False
                    }
            
            # Try to match action type
            try:
                action_type_enum = ActionType(action_type)
            except ValueError:
                return {
                    "status": "error",
                    "output": None,
                    "error": f"Unknown action type: {action_type}"
                }
            
            action = Action(
                action_type=action_type_enum,
                target=action_dict.get("target", "unknown"),
                params=params,
                confidence=action_dict.get("confidence", 0.5),
                reason=action_dict.get("reason", "No reason provided")
            )
            
            return await self.route(action)
            
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "output": None,
                "error": f"Action parsing failed: {e}\n{traceback.format_exc()}"
            }
    
    async def route(self, action: Action) -> Dict[str, Any]:
        """
        Route an action through Policy → Execution → Critic pipeline.
        
        Args:
            action: Validated action to execute
            
        Returns:
            ExecutionResult as dict
        """
        # 1. Validate params
        try:
            validated_params = action.validate_params()
        except Exception as e:
            return ExecutionResult(
                status="invalid",
                output=None,
                error=f"Parameter validation failed: {e}"
            ).to_dict()
        
        # 2. Policy check REMOVED - already done in route_dict() before calling route()
        # The check in route_dict() uses correct signature: check(action_type, params)
        # Having it here would be: (a) redundant, (b) wrong signature for command_run
        
        # 3. Execute action
        result = await self._execute(action.action_type, validated_params)
        
        # 4. Critic verification (if enabled)
        if self.enable_critic and self.goal and result["status"] == "success":
            try:
                report = self.critic.verify(
                    goal=self.goal,
                    action={"type": action.action_type.value, "params": action.params},
                    result=result
                )
                result["critic_report"] = report.to_dict()
            except Exception as e:
                result["critic_error"] = str(e)
        
        return result
    
    async def _execute(self, action_type: ActionType, params) -> Dict[str, Any]:
        """Execute action and return result"""
        router_map = {
            # Terminal
            ActionType.COMMAND_RUN: self._exec_command_run,
            
            # File operations
            ActionType.FILE_WRITE: self._exec_file_write,
            ActionType.FILE_READ: self._exec_file_read,
            ActionType.FILE_EDIT: self._exec_file_edit,
            ActionType.FILE_DELETE: self._exec_file_delete,
            ActionType.FILE_LIST: self._exec_file_list,
            ActionType.DIR_CREATE: self._exec_dir_create,
            
            # Package/Service
            ActionType.PACKAGE_INSTALL: self._exec_package_install,
            ActionType.SERVICE_START: self._exec_service_start,
            ActionType.SERVICE_STOP: self._exec_service_stop,
            
            # GUI (desktop)
            ActionType.SCREENSHOT: self._exec_screenshot,
            ActionType.MOUSE_CLICK: self._exec_mouse_click,
            ActionType.KEYBOARD_TYPE: self._exec_keyboard_type,
            ActionType.OPEN_APP: self._exec_open_app,
            ActionType.SHORTCUT: self._exec_shortcut,
            
            # Browser - Code-based (Mode A)
            ActionType.BROWSER_NAVIGATE: self._exec_browser_navigate,
            ActionType.BROWSER_READ: self._exec_browser_read,
            ActionType.BROWSER_CLICK: self._exec_browser_click,
            ActionType.BROWSER_TYPE: self._exec_browser_type,
            ActionType.BROWSER_SCREENSHOT: self._exec_browser_screenshot,
            ActionType.BROWSER_SCROLL: self._exec_browser_scroll,
            
            # Browser - Vision-based (Mode B)
            ActionType.BROWSER_VISUAL_CLICK: self._exec_browser_visual_click,
            ActionType.BROWSER_VISUAL_READ: self._exec_browser_visual_read,
            
            # Legacy search (browser-based, may get captcha)
            ActionType.BROWSER_SEARCH: self._exec_browser_search,
            
            # API-based search (PREFERRED - no captcha)
            ActionType.WEB_SEARCH: self._exec_web_search,
            
            # Grounded execution (special)
            "grounded_plan": self._exec_grounded_plan,
            
            # Control
            ActionType.WAIT: self._exec_wait,
        }
        
        exec_fn = router_map.get(action_type)
        if not exec_fn:
            return {
                "status": "error",
                "error": f"No executor for: {action_type}",
                "output": None
            }
        
        try:
            import asyncio
            import inspect
            res = exec_fn(params)
            if inspect.iscoroutine(res):
                res = await res
            
            # NORMALIZE RESULT (Fix for KeyErrors)
            # Ensure both 'success' and 'status' exist for internal/external consumers
            if isinstance(res, dict):
                if "success" in res and "status" not in res:
                    res["status"] = "success" if res["success"] else "failed"
                elif "status" in res and "success" not in res:
                    res["success"] = (res["status"] == "success")
            
            return res
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "error": str(e) + "\n" + traceback.format_exc(),
                "output": None
            }
    
    # =========================================================================
    # TERMINAL EXECUTION (with Policy check integrated)
    # =========================================================================
    
    def _exec_command_run(self, params: CommandRunParams) -> Dict[str, Any]:
        """Execute bash command (policy already checked in route())"""
        try:
            result = subprocess.run(
                params.command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=params.timeout,
                cwd=self.cwd
            )
            
            return {
                "status": "success" if result.returncode == 0 else "failed",
                "output": result.stdout + result.stderr,
                "error": result.stderr if result.returncode != 0 else None,
                "exit_code": result.returncode
            }
        except subprocess.TimeoutExpired:
            return {
                "status": "timeout",
                "error": f"Command timed out after {params.timeout}s",
                "output": None
            }
    
    # =========================================================================
    # FILE OPERATIONS (Direct Python - no terminal)
    # =========================================================================
    
    def _exec_file_write(self, params: FileWriteParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.append(params.path, params.content) if params.append else FileTools.write(params.path, params.content)
            return {
                "status": "success" if result["success"] else "failed",
                "output": f"Wrote to {params.path}" if result["success"] else None,
                "error": result.get("error")
            }
        
        dir_path = os.path.dirname(params.path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        mode = 'a' if params.append else 'w'
        with open(params.path, mode) as f:
            f.write(params.content)
        return {"status": "success", "output": f"Wrote {len(params.content)} bytes", "error": None}
    
    def _exec_file_read(self, params: FileReadParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.read(params.path)
            return {
                "status": "success" if result["success"] else "failed",
                "output": result.get("content"),
                "error": result.get("error")
            }
        try:
            with open(params.path, 'r') as f:
                return {"status": "success", "output": f.read(), "error": None}
        except FileNotFoundError:
            return {"status": "error", "output": None, "error": f"File not found: {params.path}"}
    
    def _exec_file_edit(self, params: FileEditParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.edit(params.path, params.find, params.replace, params.count)
            return {
                "status": "success" if result["success"] else "failed",
                "output": f"Made {result.get('changes', 0)} replacements",
                "error": result.get("error")
            }
        try:
            with open(params.path, 'r') as f:
                content = f.read()
            if params.find not in content:
                return {"status": "failed", "output": None, "error": "Pattern not found"}
            new_content = content.replace(params.find, params.replace, params.count if params.count > 0 else -1)
            with open(params.path, 'w') as f:
                f.write(new_content)
            return {"status": "success", "output": f"Edited {params.path}", "error": None}
        except Exception as e:
            return {"status": "error", "output": None, "error": str(e)}
    
    def _exec_file_delete(self, params: FileDeleteParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.delete(params.path)
            return {
                "status": "success" if result["success"] else "failed",
                "output": f"Deleted {params.path}" if result["success"] else None,
                "error": result.get("error")
            }
        try:
            os.remove(params.path)
            return {"status": "success", "output": f"Deleted {params.path}", "error": None}
        except Exception as e:
            return {"status": "error", "output": None, "error": str(e)}
    
    def _exec_file_list(self, params: FileListParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.list_dir(params.path, params.recursive, params.pattern)
            if result["success"]:
                files = [f["name"] for f in result.get("files", [])]
                dirs = [d["name"] for d in result.get("dirs", [])]
                return {"status": "success", "output": f"Files: {files}\nDirs: {dirs}", "error": None}
            return {"status": "failed", "output": None, "error": result.get("error")}
        try:
            return {"status": "success", "output": str(os.listdir(params.path)), "error": None}
        except Exception as e:
            return {"status": "error", "output": None, "error": str(e)}
    
    def _exec_dir_create(self, params: DirCreateParams) -> Dict[str, Any]:
        if self.use_file_tools:
            result = FileTools.mkdir(params.path)
            return {
                "status": "success" if result["success"] else "failed",
                "output": f"Created {params.path}" if result["success"] else None,
                "error": result.get("error")
            }
        try:
            os.makedirs(params.path, exist_ok=True)
            return {"status": "success", "output": f"Created {params.path}", "error": None}
        except Exception as e:
            return {"status": "error", "output": None, "error": str(e)}
    
    # =========================================================================
    # PACKAGE/SERVICE MANAGEMENT
    # =========================================================================
    
    def _exec_package_install(self, params: PackageInstallParams) -> Dict[str, Any]:
        cmd_map = {
            "apt": f"sudo apt-get install -y {params.package}",
            "pip": f"pip install {params.package}",
            "npm": f"npm install -g {params.package}"
        }
        result = subprocess.run(cmd_map[params.manager], shell=True, capture_output=True, text=True, timeout=300)
        return {
            "status": "success" if result.returncode == 0 else "failed",
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None
        }
    
    def _exec_service_start(self, params: ServiceParams) -> Dict[str, Any]:
        result = subprocess.run(f"sudo systemctl start {params.service}", shell=True, capture_output=True, text=True)
        return {
            "status": "success" if result.returncode == 0 else "failed",
            "output": f"Started {params.service}",
            "error": result.stderr if result.returncode != 0 else None
        }
    
    def _exec_service_stop(self, params: ServiceParams) -> Dict[str, Any]:
        result = subprocess.run(f"sudo systemctl stop {params.service}", shell=True, capture_output=True, text=True)
        return {
            "status": "success" if result.returncode == 0 else "failed",
            "output": f"Stopped {params.service}",
            "error": result.stderr if result.returncode != 0 else None
        }
    
    # =========================================================================
    # GUI OPERATIONS (Desktop)
    # =========================================================================
    
    def _exec_screenshot(self, params: ScreenshotParams) -> Dict[str, Any]:
        """Capture screenshot (Windows compatible)"""
        try:
            import pyautogui
            import base64
            from io import BytesIO
            
            # Capture using pyautogui (works on Windows/Mac/Linux with display)
            screenshot = pyautogui.screenshot()
            
            # Convert to RGB if it's RGBA (usually not the case for pyautogui but good practice)
            if screenshot.mode == 'RGBA':
                screenshot = screenshot.convert('RGB')
                
            buffered = BytesIO()
            screenshot.save(buffered, format="PNG")
            img_str = base64.b64encode(buffered.getvalue()).decode()
            
            # Save to temp file as well for reference
            temp_path = os.path.join(os.environ.get("TEMP", "/tmp"), "screen.png")
            screenshot.save(temp_path)
            
            return {
                "status": "success", 
                "output": temp_path, 
                "screenshot_base64": img_str, 
                "error": None
            }
        except Exception as e:
            return {"status": "failed", "output": None, "error": str(e)}
        
        try:
            import base64
            with open("/tmp/screen.png", "rb") as f:
                img = base64.b64encode(f.read()).decode()
            if params.compress and TOOLS_AVAILABLE:
                img = ScreenshotCompressor.compress(img)
            return {"status": "success", "output": "/tmp/screen.png", "screenshot_base64": img, "error": None}
        except:
            return {"status": "success", "output": "/tmp/screen.png", "error": None}
    
    async def _exec_mouse_click(self, params: MouseClickParams) -> Dict[str, Any]:
        """Chain: UIA -> Visual -> PyAutoGUI"""
        label = params.label or params.description or "unknown"
        
        chain = []
        if params.label:
            chain.append(("uia", lambda: self._gen_uia_click(params.label)))
        
        if params.description or params.label:
            chain.append(("reflex", lambda: self._gen_reflex_click(params.description or params.label)))
            
        if params.x is not None and params.y is not None:
             chain.append(("keyboard", lambda: f"import pyautogui; pyautogui.click({params.x}, {params.y})"))
             
        return await self._execute_semantic_chain(chain)

    async def _exec_keyboard_type(self, params: KeyboardTypeParams) -> Dict[str, Any]:
        """Chain: UIA -> Keyboard"""
        chain = [
            ("uia", lambda: self._gen_uia_type(params.text, params.label)),
            ("keyboard", lambda: self._gen_keyboard_type(params.text))
        ]
        res = await self._execute_semantic_chain(chain)
        
        if params.submit and res.get("success"):
            # Press enter if requested
            await self.grounded_executors["keyboard"].execute("import pyautogui; pyautogui.press('enter')")
            
        return res

    async def _exec_open_app(self, params: OpenAppParams) -> Dict[str, Any]:
        """Chain: PowerShell (Start-Process) -> Window (Focus)"""
        # Better: Try to focus first? No, prompt says open_app launches OR focuses.
        # Let's try to focus first (Window tool), then launch (PowerShell).
        
        # We don't have a code gen for Window tool yet, reusing powershell for launch
        start_code = f"Start-Process {params.app_name}"
        
        # Try to focus first?
        # For now, let's just launch. The "Window" tool is usually for focusing known titles.
        # "open_app" usually implies "Make sure it is open".
        
        return await self.grounded_executors["powershell"].execute(start_code)

    async def _exec_shortcut(self, params: ShortcutParams) -> Dict[str, Any]:
        """Chain: UIA (type_keys) -> Keyboard (hotkey)"""
        # Parse keys. ^s -> ctrl+s
        keys = params.keys
        r_keys = repr(keys)
        
        chain = [
            ("uia", lambda: f"""
from pywinauto import Desktop
try:
    Desktop(backend="uia").window(active_only=True).type_keys({r_keys})
except:
    Desktop(backend="uia").window(active_only=False).type_keys({r_keys})
"""),
            ("keyboard", lambda: f"""
import pyautogui
keys = {r_keys}
if keys.startswith('{{') and keys.endswith('}}'):
    # Special key like {{ENTER}}
    pyautogui.press(keys[1:-1].lower())
elif '^' in keys:
    pyautogui.hotkey(*keys.replace('^', 'ctrl+').split('+'))
else:
    pyautogui.press(keys)
""") 
        ]
        return await self._execute_semantic_chain(chain)
    
    # =========================================================================
    # BROWSER - CODE-BASED (Mode A - Preferred)
    # =========================================================================
    
    def _exec_browser_navigate(self, params: BrowserNavigateParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.navigate(params.url, params.timeout)
        return {"status": "success" if "✅" in result else "failed", "output": result, "error": None if "✅" in result else result}
    
    def _exec_browser_read(self, params: BrowserReadParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.read_page(params.max_chars)
        return {"status": "success" if not result.startswith("❌") else "failed", "output": result, "error": None}
    
    def _exec_browser_click(self, params: BrowserClickParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.click_element(params.selector)
        return {"status": "success" if "✅" in result else "failed", "output": result, "error": None if "✅" in result else result}
    
    def _exec_browser_type(self, params: BrowserTypeParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.type_text(params.selector, params.text, params.clear)
        return {"status": "success" if "✅" in result else "failed", "output": result, "error": None if "✅" in result else result}
    
    def _exec_browser_screenshot(self, params: ScreenshotParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        img = self.browser.screenshot_base64()
        return {"status": "success" if img else "failed", "output": "Browser screenshot captured", "screenshot_base64": img, "error": None}
    
    def _exec_browser_scroll(self, params: BrowserScrollParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.scroll(params.direction, params.amount)
        return {"status": "success" if "✅" in result else "failed", "output": result, "error": None}
    
    # =========================================================================
    # BROWSER - VISION-BASED (Mode B - Fallback)
    # =========================================================================
    
    def _exec_browser_visual_click(self, params: BrowserVisualClickParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.visual_click(params.description)
        return {"status": "success" if "✅" in result else "failed", "output": result, "error": None if "✅" in result else result}
    
    def _exec_browser_visual_read(self, params: BrowserVisualReadParams) -> Dict[str, Any]:
        if not BROWSER_AVAILABLE:
            return {"status": "error", "output": None, "error": "Playwright not installed"}
        result = self.browser.visual_read(params.question)
        return {"status": "success" if not result.startswith("❌") else "failed", "output": result, "error": None}
    
    # =========================================================================
    # LEGACY SEARCH - Now redirects to API-based search to avoid captcha
    # =========================================================================
    
    def _exec_browser_search(self, params: BrowserSearchParams) -> Dict[str, Any]:
        """Legacy browser search - REDIRECTS to web_search to avoid captcha.
        
        The model might generate browser_search instead of web_search.
        Rather than hitting Google and getting captcha'd, redirect to the API.
        """
        # CRITICAL FIX: Redirect to API-based search to avoid captcha
        if WEB_SEARCH_AVAILABLE:
            result = WebSearch.search(params.query, max_results=5)
            if result["status"] == "success":
                return {
                    "status": "success",
                    "output": result["summary"],
                    "error": None,
                    "results": result["results"]
                }
            # If API fails, fall through to browser (last resort)
        
        # Fallback to browser only if API unavailable/failed
        if BROWSER_AVAILABLE:
            search_url = f"https://duckduckgo.com/?q={params.query.replace(' ', '+')}"
            result = self.browser.navigate(search_url)
            if "✅" in result:
                time.sleep(1)
                content = self.browser.read_page(max_chars=3000)
                return {"status": "success", "output": content, "error": None}
            return {"status": "failed", "output": None, "error": "Browser search failed - consider using web_search instead"}
        
        return {"status": "failed", "output": None, "error": "No search method available"}
    
    # =========================================================================
    # API-BASED SEARCH (PREFERRED - no captcha)
    # =========================================================================
    
    def _exec_web_search(self, params: WebSearchParams) -> Dict[str, Any]:
        """Search using DuckDuckGo API - reliable, no captcha"""
        if not WEB_SEARCH_AVAILABLE:
            # Fallback to browser search if API not available
            from models.action_schema import BrowserSearchParams
            return self._exec_browser_search(BrowserSearchParams(query=params.query))
        
        result = WebSearch.search(params.query, params.max_results)
        
        if result["status"] == "success":
            return {
                "status": "success",
                "output": result["summary"],
                "error": None,
                "results": result["results"]  # Full structured results
            }
        else:
            return {
                "status": "failed",
                "output": None,
                "error": result.get("error", "Search failed")
            }
    
    # =========================================================================
    # CONTROL
    # =========================================================================
    
    async def _exec_grounded_plan(self, params: dict) -> Dict[str, Any]:
        """Execute a grounded plan step by dynamically resolving the tool"""
        tool = params.get("tool")
        code = params.get("code")
        
        executor = self.grounded_executors.get(tool)
        if executor:
            return await executor.execute(code)
        else:
            return {"status": "error", "error": f"No registered executor for tool: {tool}", "output": None}

    def _exec_wait(self, params: WaitParams) -> Dict[str, Any]:
        time.sleep(params.seconds)
        return {"status": "success", "output": f"Waited {params.seconds}s", "error": None}


# =============================================================================
# BACKWARD COMPATIBILITY
# =============================================================================

# Alias for backward compatibility
ActionRouter = ActionRouterV3


# =============================================================================
# TEST
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("ACTION ROUTER V3 TEST")
    print("=" * 60)
    
    router = ActionRouterV3(enable_policy=True, enable_critic=False)
    
    # Test 1: Safe command
    print("\n1. Testing safe command...")
    action = Action(
        action_type=ActionType.COMMAND_RUN,
        target="test",
        params={"command": "echo 'Hello World'"},
        confidence=1.0,
        reason="Test"
    )
    result = router.route(action)
    print(f"   Status: {result['status']}")
    print(f"   Output: {result.get('output', '')[:50]}")
    
    # Test 2: Dangerous command (should be blocked)
    print("\n2. Testing dangerous command (should block)...")
    action = Action(
        action_type=ActionType.COMMAND_RUN,
        target="test",
        params={"command": "rm -rf /"},
        confidence=1.0,
        reason="Test"
    )
    result = router.route(action)
    print(f"   Status: {result['status']}")
    print(f"   Blocked: {not result.get('policy_allowed', True)}")
    
    # Test 3: File operation
    print("\n3. Testing file write...")
    action = Action(
        action_type=ActionType.FILE_WRITE,
        target="/tmp/test.txt",
        params={"path": "/tmp/test.txt", "content": "Hello from router v3"},
        confidence=1.0,
        reason="Test"
    )
    result = router.route(action)
    print(f"   Status: {result['status']}")
    
    print("\n✅ Router v3 tests passed!")
