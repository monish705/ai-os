import os
import json
import time
import sys
from groq import Groq
from state import get_state
from executor import execute
from dotenv import load_dotenv

load_dotenv()

# Verify API key exists
if not os.getenv("GROQ_API_KEY"):
    raise ValueError("Please set GROQ_API_KEY in your .env file")

client = Groq()

SYSTEM_PROMPT = """
You are a computer-use agent. You have access to a Windows 11 PC.
You can view the screen via OCR and interact via mouse/keyboard/shell/browser.

You must output a JSON object with the following structure:
{
    "tool": "click | move | type | press | hotkey | shell | browse",
    "args": { ... }
}

Tools and args:
- move(x, y)
- click(x, y)
- type(text)
- press(key)
- hotkey(keys=[...])
- shell(cmd)
- browse(url, actions=[...])

Windows-specific tricks:
- Always reset mouse anchor: move(50, 50) before actions.
- Type slowly using the type tool.
- One action per step. No compound plans.
- Wait for UI to respond.

Output ONLY JSON.
"""

def main(goal):
    print(f"Goal: {goal}")
    history = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"GOAL: {goal}"}
    ]

    while True:
        # 1. Perception
        state = get_state()
        print(f"\nState Preview: {state['screen_text'][:100]}...")

        state_msg = f"CURRENT SCREEN TEXT:\n{state['screen_text']}\n\nWhat is your next action?"
        history.append({"role": "user", "content": state_msg})

        # 2. Reasoning (LLM)
        try:
            completion = client.chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=history,
                response_format={"type": "json_object"},
                temperature=0.0
            )
            response_text = completion.choices[0].message.content
            print(f"LLM Response: {response_text}")
            history.append({"role": "assistant", "content": response_text})
        except Exception as e:
            print(f"LLM Error: {e}")
            # Fallback or retry logic
            time.sleep(2)
            continue

        # 3. Execution
        try:
            action = json.loads(response_text)
            execute(action)
        except json.JSONDecodeError:
            print("Failed to parse JSON")
        except Exception as e:
            print(f"Execution Error: {e}")
        
        time.sleep(1)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        goal = sys.argv[1]
    else:
        print("--- Computer-Use Agent ---")
        goal = input("What would you like the AI to do? (e.g., 'Open Notepad and type hello'): ")
        
        if not goal.strip():
            print("No goal provided. Exiting.")
            sys.exit(0)

    main(goal)
