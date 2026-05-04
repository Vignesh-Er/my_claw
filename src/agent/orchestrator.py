"""
Orchestrator for MY_CLAW.

Manages the full lifecycle of a task session:
1. Initialize/Resume session
2. Goal decomposition (via Planner)
3. Sequential execution of sub-goals (via ReAct loop)
4. Recovery on failure
5. Session persistence
6. Performance profiling
"""

from __future__ import annotations

import uuid
import logging
from typing import Any, Dict, List, Optional

from src.inference.engine import engine
from src.agent.planner import planner
from src.agent.react_loop import ReActLoop
from src.agent.event_bus import event_bus
from src.memory.session_store import session_store
from src.ui import terminal
from src.safety.vram_monitor import vram_monitor
from src.utils.profiler import profiler

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Manages the lifecycle of a task session.
    """

    def __init__(self):
        self.current_session_id: Optional[str] = None
        self.current_state: Dict[str, Any] = {}

    async def start_task(self, task: str) -> str:
        """Entry point for a new task."""
        self.current_session_id = str(uuid.uuid4())[:8]
        self.current_state = {
            "id": self.current_session_id,
            "task": task,
            "status": "starting",
            "plan": [],
            "current_step_id": 0,
            "history": [],
        }

        terminal.print_status(f"Session ID: {self.current_session_id}")

        # 1. Planning
        terminal.print_status("Decomposing task into sub-goals...")
        try:
            plan = await planner.create_plan(task)
        except Exception as e:
            logger.error(f"Planner failed, falling back to single-step: {e}")
            plan = [{"id": 1, "goal": task, "dependencies": []}]

        self.current_state["plan"] = plan
        self.current_state["status"] = "running"
        session_store.save_session(self.current_session_id, self.current_state)

        # Emit plan to GUI
        event_bus.publish("plan", {"steps": plan})

        # 2. Sequential Execution of sub-goals
        final_summary = ""
        for step in plan:
            goal = step.get("goal", task)
            step_id = step.get("id", 0)
            self.current_state["current_step_id"] = step_id

            terminal.console.print(f"\n[bold blue]>>> Sub-goal {step_id}:[/bold blue] {goal}")
            event_bus.publish("plan_step_status", {"id": step_id, "status": "running"})

            # VRAM Monitoring
            vram_status = vram_monitor.check_and_alert()

            # Execution with Recovery Loop
            loop = ReActLoop(goal)
            result = await loop.run()

            if "Error" in result:
                terminal.print_warning(f"Step {step_id} failed. Initiating Recovery Run...")
                event_bus.publish("plan_step_status", {"id": step_id, "status": "retrying"})
                recovery_loop = ReActLoop(
                    f"RECOVERY ATTEMPT: {goal}. "
                    "Your previous attempt failed with this result: "
                    f"{result[:200]}. Try a completely different approach."
                )
                result = await recovery_loop.run()

            self.current_state["history"].append({
                "step_id": step_id,
                "goal": goal,
                "result": result,
                "vram_at_start": vram_status,
            })
            
            event_bus.publish("plan_step_status", {"id": step_id, "status": "done" if "Error" not in result else "failed"})

            final_summary += f"\nStep {step_id}: {goal}\nResult: {result}\n"
            session_store.save_session(self.current_session_id, self.current_state)

            if "Error" in result:
                terminal.print_error(f"Task failed after recovery attempt: {result}")
                self.current_state["status"] = "failed"
                session_store.save_session(self.current_session_id, self.current_state)
                return f"Task failed at step {step_id}: {result}"

            final_summary = result

        self.current_state["status"] = "completed"
        session_store.save_session(self.current_session_id, self.current_state)

        # Performance Report
        terminal.console.print(
            Panel(
                profiler.get_summary(),
                title="[bold green]Performance Profile[/bold green]",
            )
        )

        return final_summary

    async def resume_session(self, session_id: str) -> str:
        """Resume an existing session."""
        state = session_store.load_session(session_id)
        if not state:
            return f"Error: Session {session_id} not found."

        self.current_session_id = session_id
        self.current_state = state

        task = state.get("task", "unknown")
        plan = state.get("plan", [])
        current_step_id = state.get("current_step_id", 0)

        terminal.print_status(f"Resuming session {session_id}: {task}")

        # Resume from the last incomplete step
        remaining_steps = [s for s in plan if s.get("id", 0) >= current_step_id]

        if not remaining_steps:
            return "Session already completed — no remaining steps."

        final_summary = ""
        for step in remaining_steps:
            goal = step.get("goal", task)
            step_id = step.get("id", 0)
            self.current_state["current_step_id"] = step_id

            terminal.console.print(f"\n[bold blue]>>> Resuming Sub-goal {step_id}:[/bold blue] {goal}")

            loop = ReActLoop(goal)
            result = await loop.run()

            self.current_state["history"].append({
                "step_id": step_id,
                "goal": goal,
                "result": result,
            })
            session_store.save_session(self.current_session_id, self.current_state)

            if "Error" in result:
                self.current_state["status"] = "failed"
                session_store.save_session(self.current_session_id, self.current_state)
                return f"Task failed at step {step_id}: {result}"

            final_summary = result

        self.current_state["status"] = "completed"
        session_store.save_session(self.current_session_id, self.current_state)
        return final_summary


# Singleton
orchestrator = Orchestrator()
