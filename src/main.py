"""
MY_CLAW MAX PRO — Main Entry Point

Upgraded with:
- New commands: config, clear, history
- Enhanced pre-flight checks (both models, VRAM on startup)
- VRAM auto-degradation wiring
- Profiler reset per task
"""

from __future__ import annotations

import sys
import os
# Ensure project root is in path for absolute imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.config import settings
from src.ui import terminal
from src.inference.engine import engine
from src.agent.orchestrator import orchestrator
from src.memory.session_store import session_store


def setup_logging() -> None:
    """Configure logging with rotation."""
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_formatter = logging.Formatter(
        "%(asctime)s │ %(name)-24s │ %(levelname)-7s │ %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # Rotating file handler
    try:
        file_handler = RotatingFileHandler(
            "logs/my_claw.log",
            maxBytes=10485760,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(
            "%(asctime)s │ %(name)-30s │ %(levelname)-8s │ %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
    except Exception:
        pass

    # Quiet noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("ollama").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)


def wire_vram_degradation():
    """Connect VRAM monitor to inference engine for auto-degradation."""
    if settings.safety.auto_degrade_vram:
        from src.safety.vram_monitor import vram_monitor
        vram_monitor.set_callbacks(
            on_degrade=engine.degrade,
            on_restore=engine.restore,
        )


async def run_task(task: str):
    """Run a single autonomous task via the orchestrator."""
    from src.utils.profiler import profiler
    profiler.reset()
    try:
        result = await orchestrator.start_task(task)
        terminal.print_success(f"Final Result: {result}")
    except KeyboardInterrupt:
        terminal.print_warning("Task interrupted by user.")
    except Exception as e:
        terminal.print_error(f"Task failed: {e}")


async def resume_session(session_id: str):
    """Resume an existing session."""
    try:
        result = await orchestrator.resume_session(session_id)
        terminal.print_success(f"Resumed Result: {result}")
    except Exception as e:
        terminal.print_error(f"Resume failed: {e}")


def print_help():
    """Display available commands."""
    terminal.console.print(
        "\n[bold yellow]Available Commands:[/bold yellow]\n"
        "  [cyan]help[/cyan]              — Show this help message\n"
        "  [cyan]status[/cyan]            — Show system status (models, VRAM, mode)\n"
        "  [cyan]config[/cyan]            — Show current configuration\n"
        "  [cyan]gui[/cyan]               — Launch Native Desktop GUI\n"
        "  [cyan]sessions[/cyan]          — List saved sessions\n"
        "  [cyan]resume <id>[/cyan]       — Resume a saved session\n"
        "  [cyan]history[/cyan]           — Show recent task history\n"
        "  [cyan]clear[/cyan]             — Clear the terminal\n"
        "  [cyan]exit / quit / q[/cyan]   — Exit MY_CLAW\n"
        "  [cyan]<any text>[/cyan]        — Execute as an autonomous task\n"
    )


async def show_status():
    """Show system status."""
    from src.safety.vram_monitor import vram_monitor
    health = await engine.check_health()
    vram_status = vram_monitor.check_and_alert()
    terminal.print_system_status(
        primary_model=engine.primary_model,
        fallback_model=engine.fallback_model,
        primary_ok=health.get("primary_ok", False),
        fallback_ok=health.get("fallback_ok", False),
        vram_status=vram_status,
        degraded=engine._degraded,
    )


def show_config():
    """Show current configuration."""
    config_dict = {
        "Inference": settings.inference.model_dump(),
        "Agent": settings.agent.model_dump(),
        "Safety": settings.safety.model_dump(),
        "Memory": settings.memory.model_dump(),
        "UI": settings.ui.model_dump(),
    }
    terminal.print_config(config_dict)


_task_history: list[str] = []


class LaunchGUI(BaseException):
    pass

async def main():
    """Main REPL loop."""
    setup_logging()
    terminal.print_banner()

    # Pre-flight checks
    terminal.print_status("Running pre-flight checks...")

    health = await engine.check_health()
    if health.get("primary_ok"):
        terminal.print_success(f"Primary model ready: {engine.primary_model}")
    else:
        terminal.print_error(
            f"Primary model '{engine.primary_model}' not found.\n"
            f"    Run: ollama pull {engine.primary_model}"
        )
        return

    if health.get("fallback_ok"):
        terminal.print_success(f"Fallback model ready: {engine.fallback_model}")
    else:
        terminal.print_warning(f"Fallback model '{engine.fallback_model}' not available (non-critical).")

    # VRAM check
    from src.safety.vram_monitor import vram_monitor
    vram = vram_monitor.check_and_alert()
    if vram:
        terminal.print_status(f"GPU VRAM: {vram}", style="magenta")

    # Wire auto-degradation
    wire_vram_degradation()

    terminal.print_status(f"Context window: {settings.inference.context_window} tokens", style="blue")
    terminal.print_status(f"Streaming: {'enabled' if settings.inference.streaming_enabled else 'disabled'}", style="blue")

    print_help()

    while True:
        try:
            user_input = terminal.get_user_input()
            if not user_input.strip():
                continue

            cmd = user_input.strip().lower()

            if cmd in ("exit", "quit", "q"):
                terminal.print_status("Shutting down MY_CLAW MAX PRO...")
                break

            if cmd == "help":
                print_help()
                continue

            if cmd == "status":
                await show_status()
                continue

            if cmd == "config":
                show_config()
                continue

            if cmd == "gui":
                terminal.print_status("Closing terminal mode and launching Native Desktop GUI...")
                raise LaunchGUI()

            if cmd in ("clear", "cls"):
                os.system("clear" if os.name != "nt" else "cls")
                terminal.print_banner()
                continue

            if cmd == "sessions":
                sessions = session_store.list_sessions()
                if sessions:
                    for s in sessions:
                        terminal.console.print(f"  • {s}")
                else:
                    terminal.print_status("No saved sessions found.")
                continue

            if cmd.startswith("resume "):
                session_id = user_input[7:].strip()
                await resume_session(session_id)
                continue

            if cmd == "history":
                if _task_history:
                    for i, t in enumerate(_task_history[-10:], 1):
                        terminal.console.print(f"  {i}. {t}")
                else:
                    terminal.print_status("No task history yet.")
                continue

            # Default: execute as autonomous task
            _task_history.append(user_input.strip())
            await run_task(user_input)

        except KeyboardInterrupt:
            terminal.print_status("\nInterrupted by user.")
            break
        except EOFError:
            break
        except Exception as e:
            terminal.print_error(f"Unhandled error: {e}")


if __name__ == "__main__":
    launch_gui_after = False
    try:
        asyncio.run(main())
    except LaunchGUI:
        launch_gui_after = True
        
    if launch_gui_after:
        from src.ui.gui import launch_gui
        launch_gui()
