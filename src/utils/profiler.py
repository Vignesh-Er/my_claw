"""
MY_CLAW MAX PRO — Performance Profiler

Upgraded with:
- Per-tool execution time tracking
- Tool call count breakdown
- Inference time vs tool time split
- Rich table summary output
"""

import time
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ProfilerStats:
    start_time: float = field(default_factory=time.time)
    step_times: List[float] = field(default_factory=list)
    token_counts: List[int] = field(default_factory=list)
    tool_times: Dict[str, List[float]] = field(default_factory=lambda: defaultdict(list))
    tool_calls: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    inference_time: float = 0.0
    tool_exec_time: float = 0.0

    @property
    def total_time(self) -> float:
        return time.time() - self.start_time

    @property
    def avg_step_time(self) -> float:
        if not self.step_times:
            return 0.0
        return sum(self.step_times) / len(self.step_times)

    @property
    def total_tokens(self) -> int:
        return sum(self.token_counts)

    @property
    def tokens_per_sec(self) -> float:
        if self.total_time == 0:
            return 0.0
        return self.total_tokens / self.total_time


class Profiler:
    """
    Tracks performance metrics of the agent with per-tool breakdown.
    """
    def __init__(self):
        self.stats = ProfilerStats()
        self._step_start: float = 0.0
        self._inference_start: float = 0.0
        self._tool_start: float = 0.0
        self._current_tool: Optional[str] = None

    def start_step(self):
        """Mark the start of an agent step."""
        self._step_start = time.time()

    def end_step(self, tokens: int = 0):
        """Mark the end of an agent step."""
        elapsed = time.time() - self._step_start
        self.stats.step_times.append(elapsed)
        if tokens > 0:
            self.stats.token_counts.append(tokens)

    def start_inference(self):
        """Mark the start of an inference call."""
        self._inference_start = time.time()

    def end_inference(self):
        """Mark the end of an inference call."""
        self.stats.inference_time += time.time() - self._inference_start

    def start_tool(self, tool_name: str):
        """Mark the start of a tool execution."""
        self._current_tool = tool_name
        self._tool_start = time.time()

    def end_tool(self):
        """Mark the end of a tool execution."""
        if self._current_tool:
            elapsed = time.time() - self._tool_start
            self.stats.tool_times[self._current_tool].append(elapsed)
            self.stats.tool_calls[self._current_tool] += 1
            self.stats.tool_exec_time += elapsed
            self._current_tool = None

    def reset(self):
        """Reset profiler for a new task."""
        self.stats = ProfilerStats()

    def get_summary(self) -> str:
        """Generate a detailed performance summary string."""
        s = self.stats
        lines = [
            f"⏱  Total Time:       {s.total_time:.1f}s",
            f"📊 Steps:            {len(s.step_times)}",
            f"⚡ Avg Step Time:    {s.avg_step_time:.2f}s",
            f"🧠 Inference Time:   {s.inference_time:.1f}s",
            f"🔧 Tool Exec Time:   {s.tool_exec_time:.1f}s",
            f"📝 Total Tokens:     {s.total_tokens}",
            f"🚀 Throughput:       {s.tokens_per_sec:.1f} tok/s",
        ]

        if s.tool_calls:
            lines.append("")
            lines.append("── Tool Breakdown ──")
            # Sort by total time descending
            sorted_tools = sorted(
                s.tool_calls.items(),
                key=lambda x: sum(s.tool_times.get(x[0], [0.0])),
                reverse=True,
            )
            for tool_name, count in sorted_tools:
                total_t = sum(s.tool_times.get(tool_name, [0.0]))
                avg_t = total_t / count if count > 0 else 0.0
                lines.append(f"  {tool_name:<20s}  ×{count:>2d}  │  {total_t:>5.1f}s  │  avg {avg_t:.2f}s")

        return "\n".join(lines)


# Singleton
profiler = Profiler()
