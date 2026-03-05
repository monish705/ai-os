# 🧠 AI-OS: The Universal Digital Worker

![Status](https://img.shields.io/badge/Status-Prototype-orange)
![Python](https://img.shields.io/badge/Python-3.11+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

AI-OS is an autonomous computer-use agent capable of executing open-ended system administration, coding, and web browsing tasks directly on the host operating system. It bypasses fragile static automation by employing a **Two-Stream Architecture** (distinguishing between associative "thinking" and sequential "actions") to directly manipulate the OS as a human would.

**Why AI-OS?**
Rather than building physical robots that stumble over basic navigation, AI-OS embodies AI in the environment where scaling laws actually work: cyberspace.

## 🏗️ Architecture

AI-OS utilizes a robust multi-layered architecture:

1.  **Dual-Stream LLM Router (`TwoStreamModelCaller`):**
    *   Strictly separates associative reasoning (`<thinking>`) from executable output (`<action>`).
    *   Allows the LLM to process visual OCR data and system state without hallucinating malformed commands.
2.  **OS Execution Engine:**
    *   Takes parsed JSON actions and executes them via a 15-tool schema (click, type, shell execution, hotkeys).
3.  **Persistent Event Memory:**
    *   Maintains context of previous failures to self-correct in real-time.

## 🚀 Getting Started

### Prerequisites

*   Python 3.11+
*   A Groq API Key (for LLM inference)

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/ai-os.git
   cd ai-os
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up your environment variables:
   Create a `.env` file in the root directory and add your Groq API key:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

### Usage

Run the autonomous agent with a high-level goal:

```bash
python autonomous_test.py
```
*Note: Ensure you are running this in a safe environment, as the agent has the ability to execute shell commands.*

## 🛣️ Roadmap

- [ ] Provide Docker-based sandboxing to prevent host-machine manipulation.
- [ ] Add a visual web-UI dashboard for tracking agent reasoning and execution.
- [ ] Implement integration testing against the GAIA and SWE-bench benchmarks.

## 📄 License
MIT License
