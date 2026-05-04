"""
MY_CLAW ULTRA — Core ReAct Loop

Upgraded with:
- 16 tools total (3 new: web_search, read_document, analyze_image)
- GUI callback relay (every thought/action/observation pushed to UI)
- Enhanced system prompt with all 16 tools documented
- Per-tool profiling integration
"""

from __future__ import annotations

import asyncio
import logging
import time
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from src.config import settings
from src.inference.engine import engine, VRAMSwapInterrupt
from src.inference.parser import JSONParser
from src.agent.context_manager import ContextManager
from src.tools.mcp_server import (
    run_command, read_file, write_file, list_directory,
    search_files, system_info, edit_file,
    append_file, python_eval, http_request, get_process_list, find_files,
    web_search, read_document, analyze_image,
)
from src.safety.loop_breaker import loop_breaker
from src.safety.anomaly_detector import anomaly_detector
from src.safety.rate_limiter import rate_limiter
from src.memory.knowledge_base import knowledge_base
from src.agent.event_bus import event_bus
from src.utils.profiler import profiler
from src.ui import terminal

logger = logging.getLogger(__name__)


# ── Task Complexity ──────────────────────────────────────────────────

class TaskComplexity(Enum):
    SIMPLE = 1
    MODERATE = 2
    COMPLEX = 3
    VERY_COMPLEX = 4


def estimate_task_complexity(task: str) -> TaskComplexity:
    task_lower = task.lower()
    very_complex_keywords = [
        "full project", "set up entire", "migrate", "refactor all",
        "deploy", "end to end", "complete workflow",
    ]
    if any(kw in task_lower for kw in very_complex_keywords):
        return TaskComplexity.VERY_COMPLEX
    complex_keywords = [
        "batch", "multiple files", "scan all", "optimize",
        "compare", "analyze", "find and replace", "across",
        "every file", "recursive", "sweep", "search the web",
        "research", "analyze image", "read document",
    ]
    if any(kw in task_lower for kw in complex_keywords):
        return TaskComplexity.COMPLEX
    moderate_keywords = [
        "edit", "create file", "install", "configure",
        "debug", "fix", "update", "write script",
        "find", "search", "check", "google", "web search",
        "image", "document", "pdf",
    ]
    if any(kw in task_lower for kw in moderate_keywords):
        return TaskComplexity.MODERATE
    simple_keywords = [
        "list", "show", "read", "cat", "what is",
        "how much", "disk", "memory", "uptime", "date",
    ]
    if any(kw in task_lower for kw in simple_keywords):
        return TaskComplexity.SIMPLE
    return TaskComplexity.MODERATE


def get_max_steps(complexity: TaskComplexity) -> int:
    if complexity == TaskComplexity.SIMPLE:
        return settings.agent.max_steps_simple
    elif complexity == TaskComplexity.MODERATE:
        return settings.agent.max_steps_moderate
    elif complexity == TaskComplexity.COMPLEX:
        return settings.agent.max_steps_complex
    elif complexity == TaskComplexity.VERY_COMPLEX:
        return settings.agent.max_steps_complex * 2
    return settings.agent.max_steps_moderate


# ── System Prompt ────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are MY_CLAW ULTRA, a powerful autonomous AI execution engine running on local hardware.
Your goal is to help the user with system tasks, coding, file management, web research, document analysis, and image recognition.

You operate in a ReAct loop:
1. THOUGHT: Reason about the task and what to do next.
2. ACTION: Choose a tool to call with specific parameters.
3. OBSERVATION: See the output of the tool.
4. REPEAT: Continue until the task is complete.

## AVAILABLE TOOLS (16 total)

1. **run_command** — Execute a shell command.
   Params: {"command": "ls -la /tmp"}

2. **read_file** — Read the contents of a file.
   Params: {"path": "/etc/hostname"}

3. **write_file** — Create or overwrite a file.
   Params: {"path": "/tmp/test.txt", "content": "Hello World"}

4. **append_file** — Append content to a file without overwriting.
   Params: {"path": "/tmp/log.txt", "content": "New line\\n"}

5. **list_directory** — List contents of a directory.
   Params: {"path": "/home/user"}

6. **search_files** — Search for a pattern in files (grep).
   Params: {"pattern": "TODO", "path": "/project", "max_results": 20}

7. **find_files** — Find files matching a glob pattern.
   Params: {"pattern": "**/*.py", "path": "/project", "max_results": 30}

8. **system_info** — Get system info (CPU, RAM, disk, GPU).
   Params: {}

9. **edit_file** — Replace a specific text section in a file.
   Params: {"path": "/tmp/test.py", "old_text": "def old():", "new_text": "def new():"}

10. **python_eval** — Execute a Python code snippet.
    Params: {"code": "import os; print(os.getcwd())"}

11. **http_request** — Make an HTTP GET or POST request.
    Params: {"url": "https://example.com", "method": "GET"}

12. **get_process_list** — List running processes.
    Params: {"filter_name": "python"}

13. **web_search** — Search the internet using DuckDuckGo.
    Params: {"query": "latest python release date", "max_results": 5}

14. **read_document** — Read text from PDF, DOCX, TXT, MD files.
    Params: {"path": "/home/user/document.pdf"}

15. **analyze_image** — Analyze an image (identify objects, text, scenes).
    Params: {"path": "/home/user/photo.jpg", "question": "What objects are visible?"}

16. **answer** — Report the final result when the task is done.
    Params: {"summary": "Clear explanation of what was done."}

## RESPONSE FORMAT

You MUST respond ONLY with a valid JSON object:
{
  "thought": "Your internal reasoning about the current situation...",
  "action": {
    "type": "tool_name",
    "params": { ... }
  }
}

## RULES
- Always check observations carefully before deciding the next action.
- If a command fails, read the error and try a different approach.
- When the task is complete, ALWAYS use the 'answer' tool to report results.
- Never guess — use tools to verify your assumptions.
- Keep observations short by using head/tail/grep instead of cat on large files.
- If you encounter a loop, change your strategy completely.
- For web research, use web_search to find information then summarize it.
- For documents, use read_document to extract text, then analyze.
- For images, use analyze_image with a specific question about the image.
"""


class ReActLoop:
    """Core execution loop for MY_CLAW ULTRA."""

    def __init__(self, task: str):
        self.task = task
        self.context = ContextManager(SYSTEM_PROMPT)
        self.step_count = 0
        self.parser = JSONParser()
        self.tools = {
            "run_command": run_command,
            "read_file": read_file,
            "write_file": write_file,
            "append_file": append_file,
            "list_directory": list_directory,
            "search_files": search_files,
            "find_files": find_files,
            "system_info": system_info,
            "edit_file": edit_file,
            "python_eval": python_eval,
            "http_request": http_request,
            "get_process_list": get_process_list,
            "web_search": web_search,
            "read_document": read_document,
            "analyze_image": analyze_image,
            "answer": None,
        }
        self.complexity = estimate_task_complexity(task)
        self.max_steps = get_max_steps(self.complexity)

    async def _generate_with_streaming(self) -> str:
        """Generate response with optional streaming display."""
        if settings.inference.streaming_enabled:
            terminal.print_streaming_start(self.step_count, "Agent Reasoning")
            full_response = ""
            async for token in engine.generate_stream(self.context.get_messages()):
                full_response += token
                terminal.print_streaming_token(token)
            terminal.print_streaming_end()
            return full_response
        else:
            return await engine.generate(self.context.get_messages())

    async def run(self) -> str:
        """Run the loop until completion or max steps."""
        terminal.print_status(
            f"Complexity: [cyan]{self.complexity.name}[/cyan]  |  "
            f"Max steps: [cyan]{self.max_steps}[/cyan]  |  "
            f"Model: [cyan]{engine.active_model}[/cyan]",
            style="blue",
        )

        # Retrieve relevant tips from Knowledge Base
        try:
            tips = await knowledge_base.get_relevant_tips(self.task)
            if tips:
                tips_str = "\n".join([f"- {tip}" for tip in tips])
                terminal.print_status(f"Retrieved {len(tips)} tips from Knowledge Base.", style="cyan")
                enriched_prompt = SYSTEM_PROMPT + f"\n\nKNOWLEDGE BASE TIPS:\n{tips_str}"
                self.context.reset(enriched_prompt)
        except Exception as e:
            logger.debug("Knowledge Base retrieval skipped: %s", e)

        self.context.add_message("user", f"Task: {self.task}")

        loop_breaker.reset()
        anomaly_detector.reset()

        while self.step_count < self.max_steps:
            profiler.start_step()
            self.step_count += 1
            step_start = time.time()

            try:
                # 1. Think & Act (with streaming)
                profiler.start_inference()
                response_content = await self._generate_with_streaming()
                profiler.end_inference()

                self.context.add_message("assistant", response_content)

                # 2. Parse
                data = self.parser.parse(response_content)
                thought = data.get("thought", "Thinking...")
                action = data.get("action", {})
                action_type = action.get("type")
                params = action.get("params", {})

                elapsed = time.time() - step_start

                # Display (non-streaming mode only shows panel)
                if not settings.inference.streaming_enabled and settings.ui.show_thinking:
                    terminal.print_agent_thinking(self.step_count, thought)

                terminal.print_agent_action(self.step_count, f"{action_type}({params})", elapsed)

                # Emit to GUI
                event_bus.publish("thinking", {"step": self.step_count, "thought": thought})
                event_bus.publish("action", {"step": self.step_count, "tool": action_type, "params": params, "elapsed": elapsed})

                # 3. Loop Protection
                should_interrupt, hint = loop_breaker.check(action_type, params)
                if should_interrupt:
                    if "PAUSE" in hint:
                        terminal.print_error(hint)
                        return "Task paused due to infinite loop."
                    self.context.add_message("user", f"Observation: {hint}")
                    profiler.end_step(0)
                    continue

                # 4. Handle Completion
                if action_type == "answer":
                    summary = params.get("summary", "Task completed.")
                    event_bus.publish("answer", {"step": self.step_count, "summary": summary})
                    try:
                        knowledge_base.add_tip(f"Success: {summary[:100]}", source_task=self.task)
                    except Exception:
                        pass
                    profiler.end_step(self.context.count_tokens(response_content))
                    return summary

                # 5. Execute Tool with profiling and rate limiting
                if action_type in self.tools:
                    current_tokens = self.context.count_tokens(response_content)
                    pressure = current_tokens / settings.inference.context_window
                    await rate_limiter.acquire(pressure)
                    tool_func = self.tools[action_type]
                    profiler.start_tool(action_type)
                    try:
                        observation = await tool_func(**params)
                    except TypeError as e:
                        observation = f"Error: Bad parameters for '{action_type}': {e}. Check param names."
                    except Exception as e:
                        observation = f"Error executing tool '{action_type}': {str(e)}"
                    profiler.end_tool()
                else:
                    observation = f"Error: Unknown tool '{action_type}'. Available: {list(self.tools.keys())}"

                # Emit observation to GUI
                event_bus.publish("observation", {"step": self.step_count, "tool": action_type, "output": observation[:500]})

                # Truncate observation for display
                display_obs = observation[:settings.ui.truncate_output]
                if settings.ui.show_observations:
                    terminal.print_status(f"Observation: {display_obs}", style="magenta")
                self.context.add_message("user", f"Observation: {observation}")
                profiler.end_step(self.context.count_tokens(response_content))

                # 6. Anomaly Detection
                if anomaly_detector.check_output(observation):
                    return "Error: Anomaly detected in tool output. Task aborted."

            except VRAMSwapInterrupt:
                terminal.print_warning("VRAM Hot-swap detected mid-inference. Replaying reasoning step...")
                self.step_count -= 1
                continue
            except Exception as e:
                logger.error(f"Error in step {self.step_count}: {e}")
                event_bus.publish("error", {"step": self.step_count, "error": str(e)})
                if anomaly_detector.check_error(str(e)):
                    return "Error: High frequency of errors detected. Task aborted."
                self.context.add_message(
                    "user",
                    f"Observation: Error occurred - {str(e)}. "
                    "Please correct your JSON format or try a different approach."
                )
                profiler.end_step(0)

            await asyncio.sleep(0.3)

        return "Error: Maximum step limit reached without completion."
