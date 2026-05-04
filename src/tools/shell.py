"""
Sandboxed Shell Executor for MY_CLAW.

Executes commands with:
- 3-tier safety allowlist (auto/gated/blocked)
- asyncio-native subprocess execution
- Output truncation
- Timeout enforcement
"""

from __future__ import annotations

import asyncio
import shlex
import logging
import yaml
from pathlib import Path
from typing import Dict, List, Tuple

from src.config import settings

logger = logging.getLogger(__name__)


class ShellExecutor:
    """
    Executes shell commands with safety checks and allowlisting.
    """

    def __init__(self):
        self.allowlist_path = Path(settings.safety.command_allowlist_path)
        self.allowlist = self._load_allowlist()
        self._timeout = settings.safety.resource_limit_cpu_seconds

    def _load_allowlist(self) -> Dict[str, List[str]]:
        if not self.allowlist_path.exists():
            logger.warning(f"Allowlist file {self.allowlist_path} not found. Defaulting to strict mode.")
            return {"auto_execute": [], "require_approval": [], "blocked": []}

        with open(self.allowlist_path, "r") as f:
            data = yaml.safe_load(f)
        return data if data else {"auto_execute": [], "require_approval": [], "blocked": []}

    def classify_command(self, cmd_line: str) -> Tuple[str, str]:
        """
        Classify a command into 'auto', 'gated', or 'blocked'.
        Returns (tier, base_command).
        """
        try:
            parts = shlex.split(cmd_line)
        except ValueError:
            # shlex.split fails on unmatched quotes — treat as gated
            parts = cmd_line.split()

        if not parts:
            return "blocked", ""

        base_cmd = parts[0].split("/")[-1].split("\\")[-1]  # Handle both / and \ paths

        # Check for pipe chains that might smuggle blocked commands
        full_cmd_lower = cmd_line.lower()
        for blocked in self.allowlist.get("blocked", []):
            if blocked in full_cmd_lower:
                return "blocked", blocked

        if base_cmd in self.allowlist.get("auto_execute", []):
            return "auto", base_cmd

        if base_cmd in self.allowlist.get("require_approval", []):
            return "gated", base_cmd

        # Default to gated if unknown (safe fallback)
        return "gated", base_cmd

    async def execute(self, cmd_line: str) -> str:
        """Execute a command with timeout and return output."""
        try:
            process = await asyncio.create_subprocess_shell(
                cmd_line,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self._timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.communicate()
                return f"Error: Command timed out after {self._timeout}s — killed."

            output = stdout.decode(errors="replace").strip()
            error = stderr.decode(errors="replace").strip()

            # Combine stdout and stderr
            if output and error:
                result = f"{output}\n\n[stderr]\n{error}"
            else:
                result = output or error or "(no output)"

            return result[:settings.safety.max_output_chars]

        except Exception as e:
            return f"Execution failed: {str(e)}"


# Singleton
shell = ShellExecutor()
