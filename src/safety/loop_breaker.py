"""
Loop Breaker for MY_CLAW.

Tracks action history and detects repetitive loops.
Implements escalating recovery tiers (ported from Chrome Handler's loop_breaker.py):
  1. Retry with small variation
  2. Strategy change (suggest alternative approach)
  3. Human escalation (pause and ask for help)
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import List, Tuple

from src.ui import terminal

logger = logging.getLogger(__name__)


@dataclass
class ActionRecord:
    """A single recorded action."""
    step: int
    action_name: str
    action_detail: str


class LoopBreaker:
    """
    Monitors the agent's action history and detects stuck loops.

    When the same action is repeated N times with no observable state
    change, it escalates through recovery tiers.
    """

    # Thresholds for escalation (from Chrome Handler)
    TIER_1_THRESHOLD = 3   # Same action 3x → warn & suggest retry variation
    TIER_2_THRESHOLD = 5   # Same action 5x → force strategy change
    TIER_3_THRESHOLD = 7   # Same action 7x → pause and ask human

    def __init__(self) -> None:
        self._history: list[ActionRecord] = []
        self._consecutive_count: int = 0
        self._last_action_key: str = ""
        self._loops_detected: int = 0

    def record_action(self, step: int, action_name: str, action_detail: str = "") -> None:
        """Record an action taken by the agent."""
        self._history.append(ActionRecord(step, action_name, action_detail))

        # Track consecutive repetitions
        current_key = f"{action_name}:{action_detail[:100]}"
        if current_key == self._last_action_key:
            self._consecutive_count += 1
        else:
            self._consecutive_count = 1
            self._last_action_key = current_key

    def check(self, action_type: str, params: dict) -> Tuple[bool, str]:
        """
        Check if the current action constitutes a loop.
        Returns (should_interrupt, recovery_message).

        This is the simplified API used by react_loop.py. It wraps
        record_action + check_for_loop into a single call.
        """
        detail = str(params)[:100]
        step = len(self._history) + 1
        self.record_action(step, action_type, detail)
        tier, msg = self.check_for_loop()
        return tier > 0, msg

    def check_for_loop(self) -> tuple[int, str]:
        """
        Check if the agent is stuck in a loop.

        Returns:
            (tier, recovery_instruction)
            - tier 0: no loop detected
            - tier 1: suggest retry variation
            - tier 2: force strategy change
            - tier 3: human escalation needed
        """
        count = self._consecutive_count

        if count >= self.TIER_3_THRESHOLD:
            self._loops_detected += 1
            msg = (
                "PAUSE: LOOP DETECTED (Tier 3): The same action has been repeated "
                f"{count} times. The agent is stuck and needs human guidance."
            )
            logger.warning(msg)
            terminal.print_loop_warning(count, self._last_action_key.split(":")[0])
            return 3, msg

        elif count >= self.TIER_2_THRESHOLD:
            self._loops_detected += 1
            msg = (
                f"STRATEGY: LOOP DETECTED (Tier 2): Action repeated {count} times. "
                "Abandon the current approach entirely. Try a completely "
                "different method — for example, use a different command, "
                "check for typos, or re-read the error message carefully."
            )
            logger.warning(msg)
            terminal.print_loop_warning(count, self._last_action_key.split(":")[0])
            return 2, msg

        elif count >= self.TIER_1_THRESHOLD:
            self._loops_detected += 1
            msg = (
                f"HINT: LOOP DETECTED (Tier 1): Action repeated {count} times. "
                "Try a small variation: check the previous observation for clues, "
                "use different parameters, or verify your assumptions."
            )
            logger.info(msg)
            terminal.print_loop_warning(count, self._last_action_key.split(":")[0])
            return 1, msg

        return 0, ""

    def reset(self) -> None:
        """Reset history for a new task."""
        self._history.clear()
        self._consecutive_count = 0
        self._last_action_key = ""

    @property
    def stats(self) -> dict[str, int]:
        return {
            "total_actions": len(self._history),
            "loops_detected": self._loops_detected,
        }


# Singleton
loop_breaker = LoopBreaker()
