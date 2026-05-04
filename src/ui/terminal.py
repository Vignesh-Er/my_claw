"""
MY_CLAW MAX PRO — Rich Terminal UI

Upgraded with:
- MAX PRO v2.0 banner with version info
- Streaming token display (character-by-character)
- Plan display as Rich table
- Step timer display
- Enhanced dashboard layout
"""

from __future__ import annotations

import sys
import time
from rich.console import Console
from rich.panel import Panel
from rich.live import Live
from rich.table import Table
from rich.text import Text
from rich.layout import Layout
from rich.columns import Columns
from rich import box

console = Console()

VERSION = "2.0.0"


# ── Banner & Status ──────────────────────────────────────────────────

def print_banner():
    """Print the MAX PRO project banner."""
    banner = """
    ███╗   ███╗██╗   ██╗     ██████╗██╗      █████╗ ██╗    ██╗
    ████╗ ████║╚██╗ ██╔╝    ██╔════╝██║     ██╔══██╗██║    ██║
    ██╔████╔██║ ╚████╔╝     ██║     ██║     ███████║██║ █╗ ██║
    ██║╚██╔╝██║  ╚██╔╝      ██║     ██║     ██╔══██║██║███╗██║
    ██║ ╚═╝ ██║   ██║       ╚██████╗███████╗██║  ██║╚███╔███╔╝
    ╚═╝     ╚═╝   ╚═╝        ╚═════╝╚══════╝╚═╝  ╚═╝ ╚══╝╚══╝
    """
    console.print(Panel(Text(banner, style="bold cyan"), box=box.DOUBLE))
    console.print(f"[bold yellow]  Local Autonomous AI Execution Engine[/bold yellow]  [dim]│[/dim]  [bold magenta]MAX PRO v{VERSION}[/bold magenta]")
    console.print("[dim]  Hardware-constrained • MCP-compliant • Self-healing • Streaming[/dim]")
    console.print("─" * 68)


def print_status(message: str, style: str = "blue"):
    """Print a status message."""
    console.print(f"  [bold {style}]●[/bold {style}] {message}")


def print_error(message: str):
    """Print an error message."""
    console.print(f"  [bold red]✖ Error:[/bold red] {message}")


def print_success(message: str):
    """Print a success message."""
    console.print(f"  [bold green]✔ Success:[/bold green] {message}")


def print_warning(message: str):
    """Print a warning message."""
    console.print(f"  [bold yellow]⚠ Warning:[/bold yellow] {message}")


# ── Streaming Display ────────────────────────────────────────────────

def print_streaming_start(step: int, label: str = "Agent Thinking"):
    """Print the header for a streaming block."""
    console.print(f"\n  [bold yellow]💭 Step {step} — {label}[/bold yellow]")
    console.print("  [dim]" + "─" * 50 + "[/dim]")


def print_streaming_token(token: str):
    """Write a single token to the console without newline (for streaming)."""
    console.print(token, end="", highlight=False)


def print_streaming_end():
    """End a streaming block."""
    console.print()  # newline
    console.print("  [dim]" + "─" * 50 + "[/dim]")


# ── Agent Reasoning Display ──────────────────────────────────────────

def print_agent_thinking(step: int, thought: str):
    """Display the agent's reasoning for a step."""
    console.print(
        Panel(
            thought,
            title=f"[bold yellow]💭 Step {step} — Agent Thinking[/bold yellow]",
            border_style="yellow",
            padding=(0, 1),
        )
    )


def print_agent_action(step: int, action: str, elapsed: float = 0.0):
    """Display the agent's action for a step with optional timing."""
    time_str = f"  [dim]({elapsed:.1f}s)[/dim]" if elapsed > 0 else ""
    console.print(f"  [bold green]⚡ Step {step}:[/bold green] {action}{time_str}")


def print_loop_warning(count: int, action_name: str):
    """Display loop detection warning."""
    console.print(
        Panel(
            f"Repeated action: [bold]{action_name}[/bold] × {count}",
            title="[bold red]🔄 LOOP DETECTED[/bold red]",
            border_style="red",
        )
    )


def print_hitl_prompt(action_desc: str, risk_category: str, url: str = "local"):
    """Display the HITL approval prompt."""
    table = Table(box=box.ROUNDED, border_style="yellow", expand=True)
    table.add_column("Field", style="bold yellow", width=12)
    table.add_column("Value", style="white")
    table.add_row("Category", risk_category)
    table.add_row("Action", action_desc[:200])
    table.add_row("Context", url)
    console.print(Panel(table, title="[bold yellow]🛡️ HUMAN APPROVAL REQUIRED[/bold yellow]"))


# ── Plan Display ─────────────────────────────────────────────────────

def print_plan(steps: list, task: str):
    """Display the task execution plan as a Rich table."""
    table = Table(
        title=f"[bold cyan]📋 Execution Plan[/bold cyan]",
        box=box.ROUNDED,
        border_style="cyan",
        expand=True,
        show_lines=True,
    )
    table.add_column("#", style="bold white", width=4, justify="center")
    table.add_column("Sub-Goal", style="white", ratio=4)
    table.add_column("Dependencies", style="dim", width=14, justify="center")

    for step in steps:
        step_id = str(step.get("id", "?"))
        goal = step.get("goal", "Unknown")
        deps = step.get("dependencies", [])
        deps_str = ", ".join(str(d) for d in deps) if deps else "—"
        table.add_row(step_id, goal, deps_str)

    console.print()
    console.print(table)
    console.print()


# ── Config Display ───────────────────────────────────────────────────

def print_config(settings_dict: dict):
    """Display current configuration as a Rich table."""
    for section_name, section_data in settings_dict.items():
        table = Table(
            title=f"[bold cyan]{section_name}[/bold cyan]",
            box=box.SIMPLE,
            border_style="dim",
            expand=False,
        )
        table.add_column("Setting", style="bold white", width=28)
        table.add_column("Value", style="cyan")

        if isinstance(section_data, dict):
            for key, value in section_data.items():
                table.add_row(key, str(value))
        console.print(table)


# ── Status Display ───────────────────────────────────────────────────

def print_system_status(
    primary_model: str,
    fallback_model: str,
    primary_ok: bool,
    fallback_ok: bool,
    vram_status: str,
    degraded: bool,
):
    """Display system status in a Rich table."""
    table = Table(box=box.ROUNDED, border_style="blue", expand=True)
    table.add_column("Component", style="bold white", width=18)
    table.add_column("Status", style="white")

    p_status = f"[bold green]✔ {primary_model}[/bold green]" if primary_ok else f"[bold red]✖ {primary_model}[/bold red]"
    f_status = f"[bold green]✔ {fallback_model}[/bold green]" if fallback_ok else f"[bold red]✖ {fallback_model}[/bold red]"
    mode = "[bold red]⚠ DEGRADED (fallback)[/bold red]" if degraded else "[bold green]● NORMAL[/bold green]"

    table.add_row("Primary Model", p_status)
    table.add_row("Fallback Model", f_status)
    table.add_row("Operating Mode", mode)
    table.add_row("GPU VRAM", vram_status or "N/A")

    console.print(Panel(table, title="[bold blue]📊 System Status[/bold blue]"))


# ── User Input ───────────────────────────────────────────────────────

def get_user_input() -> str:
    """Get input from the user."""
    return console.input("\n[bold cyan]  my_claw>[/bold cyan] ")


# ── Live Dashboard ───────────────────────────────────────────────────

class Dashboard:
    """
    Live dashboard for displaying agent progress during execution.
    """
    def __init__(self, task: str):
        self.task = task
        self.steps: list[str] = []
        self.current_thought = "Initializing..."
        self.vram_usage = "N/A"
        self.step_count = 0

    def update(self, thought: str, action: str, vram: str | None = None):
        self.current_thought = thought
        self.steps.append(action)
        self.step_count += 1
        if vram:
            self.vram_usage = vram

    def generate_layout(self) -> Layout:
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main"),
            Layout(name="footer", size=3)
        )

        # Header
        header_table = Table.grid(expand=True)
        header_table.add_column(justify="left", ratio=1)
        header_table.add_column(justify="right", ratio=1)
        header_table.add_row(
            f"[bold cyan]Task:[/bold cyan] {self.task}",
            f"[bold magenta]VRAM:[/bold magenta] {self.vram_usage}  |  Step: {self.step_count}"
        )
        layout["header"].update(Panel(header_table))

        # Main
        main_table = Table(box=box.SIMPLE, expand=True)
        main_table.add_column("Step", width=4)
        main_table.add_column("Action", style="green")
        for i, step in enumerate(self.steps[-10:], 1):  # Show last 10
            main_table.add_row(str(i), step[:80])

        layout["main"].split_row(
            Layout(Panel(self.current_thought, title="[bold yellow]Agent Thinking[/bold yellow]"), ratio=2),
            Layout(Panel(main_table, title="[bold green]Execution Chain[/bold green]"), ratio=1)
        )

        # Footer
        layout["footer"].update(Panel(f"[bold white]MY_CLAW MAX PRO v{VERSION}  │  Press Ctrl+C to interrupt[/bold white]", justify="center"))

        return layout
