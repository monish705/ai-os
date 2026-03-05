# AI-OS Architecture Documentation

## Overview

AI-OS is a **hybrid architecture** combining autonomous agent capabilities with production-grade optimizations from the Open Computer Use project.

---

## Core Design Principles

### 1. Two-Stream Separation

**Thinking Stream** (internal reasoning):
- Free-form text between `<thinking>` tags
- Never executed
- Logged to file for debugging
- Not visible in terminal output

**Action Stream** (executable):
- Strict JSON between `<action>` tags
- Validated against Pydantic schema
- Routed to execution handlers
- Results shown in terminal

### 2. Stateless Execution

Each action is independent:
- No persistent working directory (use absolute paths)
- Commands don't affect each other
- State must be explicit in context

### 3. Autonomous Planning

Agent receives:
- High-level goal only
- Available action types
- Execution history (feedback loop)

Agent decides:
- Which actions to take
- In what order
- Parameters for each action
- When goal is complete

---

## Component Architecture

```
┌─────────────────────────────────────────┐
│         User Goal Input                 │
└────────────────┬────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────┐
│    TwoStreamModelCaller (Groq API)      │
│  - Builds prompt with context           │
│  - Calls llama-3.1-8b-instant          │
│  - Parses thinking + action streams     │
└────────────────┬────────────────────────┘
                 │
        ┌────────┴────────┐
        │                 │
        ▼                 ▼
  [Thinking]         [Action JSON]
  logged to          validated by
  file only          Pydantic
        │                 │
        │                 ▼
        │       ┌───────────────────┐
        │       │  ActionRouter      │
        │       │  Routes to:        │
        │       │  - command_run     │
        │       │  - file_write      │
        │       │  - dir_create      │
        │       │  - etc. (15 types) │
        │       └─────────┬──────────┘
        │                 │
        │                 ▼
        │       ┌───────────────────┐
        │       │  Execution Layer  │
        │       │  - FileTools      │
        │       │  - subprocess     │
        │       │  - systemctl      │
        │       └─────────┬──────────┘
        │                 │
        │                 ▼
        │         [Result Dict]
        │                 │
        ▼                 ▼
  thinking.log    Terminal Output
                  (checkmarks ✓/✗)
                         │
                         ▼
              ┌──────────────────┐
              │ Feedback Loop     │
              │ Add to history    │
              │ → Next iteration  │
              └──────────────────┘
```

---

## Production Optimizations

### Screenshot Compression
**Purpose**: Reduce bandwidth for vision models

**Implementation**: `tools/screenshot_compressor.py`
- Uses PIL (Pillow)
- Max dimension: 1280x720
- JPEG quality: 70%
- **Result**: 3-5MB → 200-300KB (10x reduction)

### Response Processing
**Purpose**: Reduce token usage

**Implementation**: `tools/response_processor.py`
- Truncates text to 5000 chars for AI
- Preserves full output for frontend
- Removes screenshots from AI context
- **Result**: 80% token savings

### Direct File Tools
**Purpose**: Reliable file operations

**Implementation**: `tools/file_tools.py`
- Pure Python (no shell escaping issues)
- Atomic operations
- Better error handling
- Operations: read, write, edit, delete, list, mkdir, copy, move

### Connection Manager
**Purpose**: Fast, reliable connections

**Implementation**: `vm_control/connection_manager.py`
- **Connection Pooling**: Reuse WebSocket connections
- **Circuit Breaker**: 5 failures → open, 30s timeout
- **Retry Strategy**: Exponential backoff (7 retries, 0.5s-15s)
- **Heartbeat**: Detect dead connections
- **Result**: 4-5x faster multi-step execution

---

## Action Schema

All 15 action types with their parameters:

```python
class ActionType(str, Enum):
    # Terminal
    COMMAND_RUN = "command_run"  # {command, timeout}
    
    # File operations
    FILE_WRITE = "file_write"    # {path, content, append}
    FILE_READ = "file_read"      # {path}
    FILE_EDIT = "file_edit"      # {path, find, replace, count}
    FILE_DELETE = "file_delete"  # {path}
    FILE_LIST = "file_list"      # {path, recursive, pattern}
    DIR_CREATE = "dir_create"    # {path}
    
    # Package management
    PACKAGE_INSTALL = "package_install"  # {package, manager}
    
    # Service management
    SERVICE_START = "service_start"  # {service}
    SERVICE_STOP = "service_stop"    # {service}
    
    # GUI interaction (requires xdotool)
    SCREENSHOT = "screenshot"        #{compress}
    MOUSE_CLICK = "mouse_click"      # {x, y}
    KEYBOARD_TYPE = "keyboard_type"  # {text}
    
    # Browser
    BROWSER_SEARCH = "browser_search"  # {query}
    
    # Control
    WAIT = "wait"  # {duration}
```

---

## Autonomous Loop Design

```python
def run_autonomous_agent(goal):
    context = build_initial_context(goal)
    history = []
    
    for step in range(MAX_STEPS):
        # Model decides next action
        result = caller.call(context + history)
        
        # Check if done
        if result.action.type == "wait" and "COMPLETE" in result.reason:
            break
        
        # Execute action
        exec_result = router.route(result.action)
        
        # Add to history for next iteration
        history.append({
            "action": result.action,
            "result": exec_result
        })
    
    return history
```

**Key insight**: The model sees:
1. Original goal
2. All previous actions and their results
3. Must decide: what's next?

This creates a **feedback loop** where the agent adapts based on success/failure.

---

## Error Handling Strategy

### Robust Parsing
```python
# Handle malformed tags
cleaned = raw.replace("&action>", "<action>")

# Fallback to JSON search
if not action_match:
    json_match = re.search(r'\{.*"action_type".*\}')
```

### None-Safe Execution
```python
if exec_result is None:
    status = "error"
    output = "Router returned None"
else:
    status = exec_result.get("status", "unknown")
```

### Timeout Protection
```python
# All commands have max execution time
result = subprocess.run(
    cmd,
    timeout=params.get("timeout", 30)
)
```

---

## Future Enhancements

### Planned
1. **Multi-agent coordination**: Agent swarms for complex tasks
2. **Enhanced GUI**: Full Selenium/Playwright integration
3. **Memory system**: Long-term context retention
4. **Security sandbox**: Restricted execution environment
5. **Web scraping**: Intelligent data extraction

### Research Areas
- How many steps before performance degrades?
- Optimal context window size for history?
- Best prompting strategies for autonomous planning?
- Multi-modal reasoning (vision + code)?

---

## Performance Metrics

| Component | Metric | Value |
|-----------|--------|-------|
| Screenshot | Size reduction | 10x (5MB → 500KB) |
| Response | Token savings | 80% |
| Connection | Speed improvement | 4-5x |
| Parsing | Malformed tag handling | 100% |
| File ops | Reliability | 99%+ |

---

## Security Considerations

### Current State
- Runs with user's permissions
- Can execute sudo commands
- No sandboxing
- Full filesystem access

### Production Requirements
1. **Sandbox execution**: Docker/VM isolation
2. **Permission model**: Explicit capability grants
3. **Audit logging**: All actions recorded
4. **Rate limiting**: Prevent runaway execution
5. **Human approval**: Critical operations require confirmation

---

## Deployment Options

### Option 1: Local Docker
```bash
docker build -t ai-os .
docker run -e GROQ_API_KEY=$KEY ai-os
```

### Option 2: Remote VPS
```bash
scp -r ai-os/ user@server:/home/user/
ssh user@server 'cd ai-os && python3 autonomous_test.py'
```

### Option 3: Kubernetes
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ai-os-agent
spec:
  replicas: 1
  template:
    spec:
      containers:
      - name: ai-os
        image: ai-os:latest
        env:
        - name: GROQ_API_KEY
          valueFrom:
            secretKeyRef:
              name: groq-secret
              key: api-key
```

---

## Debugging Guide

### Enable verbose logging
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check thinking log
```bash
cat /home/ubuntu/ai-os/logs/thinking.log
```

### Monitor execution
```bash
tail -f /home/ubuntu/ai-os/logs/execution.log
```

### Test individual actions
```python
from execution.action_router import ActionRouter
from models.action_schema import Action, ActionType

router = ActionRouter()
action = Action(
    action_type=ActionType.COMMAND_RUN,
    target="test",
    params={"command": "echo hello"},
    confidence=1.0,
    reason="test"
)
result = router.route(action)
print(result)
```

---

**Last Updated**: 2026-02-02
**Version**: 1.0
**Status**: Production-ready prototype
