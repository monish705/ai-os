"""
Action Schema Definitions - The Rosetta Stone (v2 - Hybrid Architecture)

Every possible action the AI can take, with strict Pydantic validation.
The model can ONLY output these. Nothing else reaches execution.

v2 Changes:
- Added FILE_EDIT, FILE_DELETE, FILE_LIST, DIR_CREATE for direct file tools
- Added BROWSER_SEARCH for search-first strategy
- v3: Added StructuredResult for robust execution contracts
"""
from pydantic import BaseModel, Field, validator
from typing import Literal, Optional, Dict, Any, List
from enum import Enum


class ActionType(str, Enum):
    """All valid action types - the model can ONLY use these"""
    # Terminal
    COMMAND_RUN = "command_run"
    
    # File operations (direct, no terminal)
    FILE_WRITE = "file_write"
    FILE_READ = "file_read"
    FILE_EDIT = "file_edit"
    FILE_DELETE = "file_delete"
    FILE_LIST = "file_list"
    DIR_CREATE = "dir_create"
    
    # Package management
    PACKAGE_INSTALL = "package_install"
    
    # Service management
    SERVICE_START = "service_start"
    SERVICE_STOP = "service_stop"
    
    # GUI interaction (desktop)
    SCREENSHOT = "screenshot"
    MOUSE_CLICK = "mouse_click"
    KEYBOARD_TYPE = "keyboard_type"
    SHORTCUT = "shortcut"
    OPEN_APP = "open_app"
    
    # Browser - Code-based (Mode A - PREFERRED)
    BROWSER_NAVIGATE = "browser_navigate"
    BROWSER_READ = "browser_read"
    BROWSER_CLICK = "browser_click"
    BROWSER_TYPE = "browser_type"
    BROWSER_SCREENSHOT = "browser_screenshot"
    BROWSER_SCROLL = "browser_scroll"
    
    # Browser - Vision-based (Mode B - FALLBACK)
    BROWSER_VISUAL_CLICK = "browser_visual_click"
    BROWSER_VISUAL_READ = "browser_visual_read"
    
    # Legacy search
    BROWSER_SEARCH = "browser_search"
    
    # API-based search (PREFERRED - no captcha)
    WEB_SEARCH = "web_search"
    
    # Control
    WAIT = "wait"


# === PARAMETER SCHEMAS PER ACTION TYPE ===

class CommandRunParams(BaseModel):
    """Execute a bash command"""
    command: str = Field(..., description="The exact command to run")
    timeout: int = Field(30, description="Timeout in seconds")
    
    @validator('command')
    def command_not_empty(cls, v):
        if not v.strip():
            raise ValueError("Command cannot be empty")
        return v


class FileWriteParams(BaseModel):
    """Write content to a file (uses direct Python, not terminal)"""
    path: str = Field(..., description="Absolute file path")
    content: str = Field(..., description="File content")
    append: bool = Field(False, description="Append vs overwrite")


class FileReadParams(BaseModel):
    """Read a file (uses direct Python, not terminal)"""
    path: str = Field(..., description="Absolute file path")


class FileEditParams(BaseModel):
    """Find and replace in a file - NEW for direct file tools"""
    path: str = Field(..., description="Absolute file path")
    find: str = Field(..., description="Text to find")
    replace: str = Field(..., description="Replacement text")
    count: int = Field(-1, description="Max replacements (-1 = all)")


class FileDeleteParams(BaseModel):
    """Delete a file - NEW for direct file tools"""
    path: str = Field(..., description="Absolute file path")


class FileListParams(BaseModel):
    """List directory contents - NEW for direct file tools"""
    path: str = Field(..., description="Absolute directory path")
    recursive: bool = Field(False, description="Include subdirectories")
    pattern: str = Field("*", description="Glob pattern filter")


class DirCreateParams(BaseModel):
    """Create directory - NEW (equivalent to mkdir -p)"""
    path: str = Field(..., description="Absolute directory path")


class PackageInstallParams(BaseModel):
    """Install a package"""
    package: str = Field(..., description="Package name")
    manager: Literal["apt", "pip", "npm"] = Field("apt", description="Package manager")


class ServiceParams(BaseModel):
    """Start/stop a service"""
    service: str = Field(..., description="Service name")


class ScreenshotParams(BaseModel):
    """Take a screenshot - no params needed"""
    compress: bool = Field(True, description="Compress screenshot (JPEG 70%)")


class MouseClickParams(BaseModel):
    """Click at coordinates or semantic target"""
    x: Optional[int] = Field(None, description="X coordinate (PyAutoGUI fallback)")
    y: Optional[int] = Field(None, description="Y coordinate (PyAutoGUI fallback)")
    label: Optional[str] = Field(None, description="Semantic label of the element (UIA lane)")
    description: Optional[str] = Field(None, description="Visual description for Vision fallback")
    button: Literal["left", "right", "middle"] = Field("left")


class KeyboardTypeParams(BaseModel):
    """Type text into target"""
    text: str = Field(..., description="Text to type")
    label: Optional[str] = Field(None, description="Label of the input field (UIA lane)")
    description: Optional[str] = Field(None, description="Visual description for Vision fallback")
    submit: bool = Field(False, description="Press Enter after typing") 

class ShortcutParams(BaseModel):
    """Send keyboard shortcut"""
    keys: str = Field(..., description="Key combination (e.g. '^s', '%{F4}')")

class OpenAppParams(BaseModel):
    """Open or focus an application"""
    app_name: str = Field(..., description="Name of the application executable or title")

class BrowserNavigateParams(BaseModel):
    """Navigate browser to URL"""
    url: str = Field(..., description="URL to navigate to")
    timeout: int = Field(30000, description="Timeout in milliseconds")


class BrowserReadParams(BaseModel):
    """Read page text content"""
    max_chars: int = Field(5000, description="Max characters to return")


class BrowserClickParams(BaseModel):
    """Click element by selector or text"""
    selector: str = Field(..., description="CSS selector or text to click")


class BrowserTypeParams(BaseModel):
    """Type text into input element"""
    selector: str = Field(..., description="CSS selector or placeholder")
    text: str = Field(..., description="Text to type")
    clear: bool = Field(True, description="Clear existing text first")


class BrowserScrollParams(BaseModel):
    """Scroll the page"""
    direction: Literal["up", "down"] = Field("down", description="Scroll direction")
    amount: int = Field(500, description="Scroll amount in pixels")


class BrowserVisualClickParams(BaseModel):
    """Vision-based click (fallback for complex UI)"""
    description: str = Field(..., description="Natural language description of element")


class BrowserVisualReadParams(BaseModel):
    """Ask vision model about page content"""
    question: str = Field(..., description="Question about the page")


class BrowserSearchParams(BaseModel):
    """Search via browser (legacy - may get captcha)"""
    query: str = Field(..., description="Search query")


class WebSearchParams(BaseModel):
    """API-based web search (PREFERRED - no captcha)"""
    query: str = Field(..., description="Search query")
    max_results: int = Field(5, description="Maximum number of results")


class WaitParams(BaseModel):
    """Wait for a duration"""
    seconds: int = Field(1, description="Seconds to wait")


# === THE ACTION MODEL ===

class Action(BaseModel):
    """
    The ONLY thing the model can output for execution.
    This is validated before anything touches the system.
    """
    action_type: ActionType = Field(..., description="Type of action")
    target: str = Field(..., description="What this acts on")
    params: Dict[str, Any] = Field(default_factory=dict, description="Action parameters")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence 0.0-1.0")
    reason: str = Field(..., description="Why this action")
    
    def validate_params(self) -> BaseModel:
        """Validate params against the correct schema for this action type"""
        schema_map = {
            # Terminal
            ActionType.COMMAND_RUN: CommandRunParams,
            
            # File operations (direct)
            ActionType.FILE_WRITE: FileWriteParams,
            ActionType.FILE_READ: FileReadParams,
            ActionType.FILE_EDIT: FileEditParams,
            ActionType.FILE_DELETE: FileDeleteParams,
            ActionType.FILE_LIST: FileListParams,
            ActionType.DIR_CREATE: DirCreateParams,
            
            # Package/Service
            ActionType.PACKAGE_INSTALL: PackageInstallParams,
            ActionType.SERVICE_START: ServiceParams,
            ActionType.SERVICE_STOP: ServiceParams,
            
            # GUI (desktop)
            ActionType.SCREENSHOT: ScreenshotParams,
            ActionType.MOUSE_CLICK: MouseClickParams,
            ActionType.KEYBOARD_TYPE: KeyboardTypeParams,
            ActionType.SHORTCUT: ShortcutParams,
            ActionType.OPEN_APP: OpenAppParams,
            
            # Browser - Code-based (Mode A)
            ActionType.BROWSER_NAVIGATE: BrowserNavigateParams,
            ActionType.BROWSER_READ: BrowserReadParams,
            ActionType.BROWSER_CLICK: BrowserClickParams,
            ActionType.BROWSER_TYPE: BrowserTypeParams,
            ActionType.BROWSER_SCREENSHOT: ScreenshotParams,
            ActionType.BROWSER_SCROLL: BrowserScrollParams,
            
            # Browser - Vision-based (Mode B)
            ActionType.BROWSER_VISUAL_CLICK: BrowserVisualClickParams,
            ActionType.BROWSER_VISUAL_READ: BrowserVisualReadParams,
            
            # Legacy search
            ActionType.BROWSER_SEARCH: BrowserSearchParams,
            
            # API-based search (PREFERRED)
            ActionType.WEB_SEARCH: WebSearchParams,
            
            # Control
            ActionType.WAIT: WaitParams,
        }
        
        schema = schema_map.get(self.action_type)
        if not schema:
            raise ValueError(f"Unknown action type: {self.action_type}")
        
        return schema(**self.params)


class ModelOutput(BaseModel):
    """
    Two-stream output: thinking + action
    Only the action is executed. Thinking is logged.
    """
    thinking: str = Field(..., description="Free-form reasoning (never executed)")
    action: Action = Field(..., description="The executable action (validated)")


# === EXECUTION CONTRACTS (FIX 1) ===

class ErrorDetails(BaseModel):
    """Standardized error reporting"""
    type: str = Field(..., description="ElementNotFound, Timeout, etc.")
    details: str
    recovery_hint: Optional[str] = None

class StructuredResult(BaseModel):
    """
    Robust execution result that Executors MUST return.
    No more simple booleans. We want proof.
    """
    success: bool
    output: Optional[str] = None
    evidence: Dict[str, Any] = Field(default_factory=dict, description="Screenshots, element trees, diffs")
    error: Optional[ErrorDetails] = None
    
    def to_dict(self) -> dict:
        return self.model_dump()
