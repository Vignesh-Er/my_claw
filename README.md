# MY_CLAW MAX PRO v2.0.0 — Local Autonomous AI Execution Engine

**MY_CLAW MAX PRO** is a production-grade, local autonomous execution engine designed specifically to operate safely and efficiently on hardware-constrained environments (such as machines with an RTX 3050 4GB GPU). 

![Mission Control GUI](docs/mission_control_gui.png)
*Figure 1: The Native Desktop Mission Control Dashboard.*

![Terminal Mode](docs/terminal_mode.png)
*Figure 2: Headless Terminal Mode with ReAct Reasoning.*

It acts as an autonomous "Mission Control" capable of taking high-level user tasks, breaking them down into dependency-aware sub-goals, and executing them using an integrated arsenal of MCP-compliant tools—all while dynamically managing hardware constraints.

---

## 🚀 Key Specifications & Features

- **Dual-Model Inference Engine**: Natively routes reasoning tasks through `gemma4:e4b` (Primary) for high intelligence. Automatically detects VRAM pressure and seamlessly falls back to `qwen3:4b` (Fallback) without state loss.
- **Mission Control GUI**: A custom-built Native Desktop dashboard featuring a real-time Dependency-Aware DAG (Directed Acyclic Graph) Planner Visualizer, Telemetry streams, and a dynamic Knowledge Base editor.
- **Event-Driven Architecture**: Fully decoupled backend-to-frontend communication using a strict `EventBus` with thread-safe publisher/subscriber patterns.
- **MCP-Compliant Tool Arsenal**: Secure tools for file I/O, Web Searching (DuckDuckGo), Process Management, PDF/Document parsing, and Vision/Image Analysis.
- **Hardware-Aware Execution**: Implements a Token-Bucket Rate Limiter to throttle tool spam and auto-compresses outputs during extreme context window pressure (up to 8192 tokens).
- **Self-Healing ReAct Loop**: Automatically detects logic failures, missing variables, or execution anomalies and initiates a Recovery Loop to self-correct before continuing.
- **3-Tier Safety System**: 
  1. **HITL (Human-in-the-Loop)**: Pauses execution for risky actions (like file overwrites) awaiting human GUI approval.
  2. **Loop Breaker**: Prevents infinite tool-call recursion.
  3. **Anomaly Detector**: Truncates wildly unexpected outputs to protect context bounds.

---

## 🛠️ How to Use

### Prerequisites
1. **Python 3.10+** (Virtual environment recommended)
2. **Ollama** installed and running locally.
3. Pull the required models:
   ```bash
   ollama pull gemma:4b
   ollama pull qwen3:4b
   ```

### Installation
```bash
git clone https://github.com/Vignesh-Er/my_claw.git
cd my_claw
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Launching the System
To launch the primary terminal interface:
```bash
./venv/bin/python3 src/main.py
```

### Modes of Operation
*   **Terminal Mode**: The default interactive CLI. You can type `status`, `history`, `sessions`, or simply type a request like *"Analyze my logs folder and summarize errors"* to trigger the autonomous engine.
*   **Mission Control Dashboard**: While in the terminal, type the command `gui` and press Enter. This will hand off execution to the Native Desktop UI, providing full visual telemetry.

---

## 📂 Project Structure & Files

The project is highly modular, split into specialized subsystems:

### Core Execution (`src/agent/`)
*   `react_loop.py`: The brain of the agent. Executes the Reason → Act → Observe cycle and handles self-correction/recovery.
*   `orchestrator.py`: Breaks down complex user requests into topological dependencies and feeds them to the ReAct loop.
*   `planner.py`: Generates the dependency graph (DAG) for the Orchestrator.
*   `event_bus.py`: A thread-safe Pub/Sub bus ensuring the asyncio background loops can communicate with the Tkinter GUI.
*   `context_manager.py`: Manages the 8192-token context window sliding buffer.

### Safety & Hardware (`src/safety/`)
*   `vram_monitor.py`: Polls `nvidia-smi`. Raises a `VRAMSwapInterrupt` if VRAM exceeds 90%, triggering deterministic hot-swapping.
*   `rate_limiter.py`: Dynamic Token-Bucket limiter that slashes tool velocity if the context window exceeds 80% saturation.
*   `hitl_controller.py`: Intercepts high-risk commands and triggers asynchronous pop-ups awaiting operator approval.
*   `anomaly_detector.py` & `loop_breaker.py`: Defenses against infinite reasoning loops and malformed tool outputs.

### Inference (`src/inference/`)
*   `engine.py`: The Ollama client wrapper. Manages the dual-model routing, streaming responses, and exponential backoff.
*   `parser.py`: Robust JSON extractor to pull structured tool commands from the agent's free-text reasoning.

### Tool Arsenal (`src/tools/`)
*   `mcp_server.py`: The unified interface for file I/O, web search, PDF/Docx reading, and image analysis. Includes aggressive truncation logic for safety.
*   `shell_executor.py`: Sandbox for running native Bash commands and Python evaluations.

### Memory (`src/memory/`)
*   `knowledge_base.py`: The agent's Semantic Memory. Embeds user corrections as local vectors so the agent "learns" from past mistakes. Concurrency-safe for live editing.
*   `session_store.py`: Persists execution state to disk so you can resume interrupted tasks.

### User Interface (`src/ui/`)
*   `gui.py`: The 5-zone Mission Control dashboard built with CustomTkinter. Features the Dependency-Aware DAG visualizer and real-time telemetry updates.
*   `terminal.py`: Rich text-based console output for the headless mode.

### Configuration (`config/`)
*   `config.yaml`: Global settings for inference, paths, and safety thresholds.
*   `allowlist.yaml`: Strict definitions of which bash commands are auto-approved, gated, or blocked.

---
*Built for resilient, localized autonomy.*
