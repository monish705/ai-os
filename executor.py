from simple_tools import click, move, type_text, press, hotkey, run_shell
from browser import browse

def execute(action):
    """Executes a single action dictionary."""
    tool = action.get("tool")
    args = action.get("args", {})

    print(f"Executing: {tool} with {args}")

    if tool == "click":
        click(**args)
    elif tool == "move":
        move(**args)
    elif tool == "type":
        type_text(**args)
    elif tool == "press":
        press(**args)
    elif tool == "hotkey":
        hotkey(*args.get("keys", []))
    elif tool == "shell":
        return run_shell(args.get("cmd"))
    elif tool == "browse":
        return browse(**args)
    else:
        print(f"Unknown tool: {tool}")
