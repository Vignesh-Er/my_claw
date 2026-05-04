"""
Human-in-the-Loop (HITL) Controller for MY_CLAW.

Implements the Asynchronous Safepoint Pattern (from Chrome Handler):
- Classifies agent actions into risk categories using regex patterns
- Pauses execution for human approval on critical actions
- Uses asyncio-friendly input via run_in_executor to keep event loop alive
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple

from src.ui import terminal

logger = logging.getLogger(__name__)


# ── Risk Classification (ported from Chrome Handler) ─────────────────

class RiskLevel(Enum):
    SAFE = "safe"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class RiskAssessment:
    """Result of analyzing an action for risk."""
    level: RiskLevel
    category: str
    description: str
    keywords_matched: list[str] = field(default_factory=list)


# Keyword patterns grouped by risk category
RISK_PATTERNS: dict[str, tuple[RiskLevel, list[str]]] = {
    "🗑️ Destructive Action": (
        RiskLevel.CRITICAL,
        [
            r"\brm\b", r"\bdelete\b", r"\bremove\b", r"\bdrop\b",
            r"\bformat\b", r"\bwipe\b", r"\btruncate\b", r"\bpurge\b",
        ],
    ),
    "⚙️ System Modification": (
        RiskLevel.HIGH,
        [
            r"\binstall\b", r"\buninstall\b", r"\bupgrade\b", r"\bchmod\b",
            r"\bchown\b", r"\bmkdir\b", r"\bmv\b", r"\bcp\b",
            r"\bsystemctl\b", r"\bservice\b",
        ],
    ),
    "📝 File Write": (
        RiskLevel.HIGH,
        [
            r"\bwrite\b", r"\boverwrite\b", r"\bsave\b", r"\bappend\b",
            r"\bcreate\b", r"\btouch\b",
        ],
    ),
    "🌐 Network Action": (
        RiskLevel.MEDIUM,
        [
            r"\bcurl\b", r"\bwget\b", r"\bssh\b", r"\bscp\b",
            r"\bfetch\b", r"\bdownload\b", r"\bupload\b",
        ],
    ),
    "🔧 Code Execution": (
        RiskLevel.MEDIUM,
        [
            r"\bpython\b", r"\bnode\b", r"\bbash\b", r"\bexec\b",
            r"\beval\b", r"\bscript\b",
        ],
    ),
}


class CriticalActionDetector:
    """Scans action descriptions for risk signals (ported from Chrome Handler)."""

    def assess(self, action_text: str) -> RiskAssessment:
        """
        Analyze text for risk keywords.
        Returns the highest-risk match found.
        """
        if not action_text:
            return RiskAssessment(
                level=RiskLevel.SAFE, category="Navigation", description="No risk detected."
            )

        text_lower = action_text.lower()
        best: Optional[RiskAssessment] = None

        for category, (level, patterns) in RISK_PATTERNS.items():
            matched = [p for p in patterns if re.search(p, text_lower)]
            if matched:
                candidate = RiskAssessment(
                    level=level,
                    category=category,
                    description=action_text[:200],
                    keywords_matched=[re.sub(r"\\b", "", m) for m in matched],
                )
                if best is None or list(RiskLevel).index(level) > list(RiskLevel).index(best.level):
                    best = candidate

        return best or RiskAssessment(
            level=RiskLevel.SAFE, category="🟢 Safe", description="Standard operation."
        )


class HITLController:
    """
    Human-in-the-Loop controller using the Asynchronous Safepoint Pattern.

    When a critical action is detected, execution pauses via asyncio
    (NOT blocking the event loop), keeping all async tasks alive.
    """

    def __init__(self) -> None:
        self.detector = CriticalActionDetector()
        self._approval_count = 0
        self._denial_count = 0
        self._gui_callback = None

    def set_gui_callback(self, callback):
        """Set an async callback to handle HITL requests via GUI instead of terminal."""
        self._gui_callback = callback

    async def _async_input(self, prompt: str) -> str:
        """
        Non-blocking terminal input using run_in_executor.
        This keeps the asyncio event loop alive (critical fix from Chrome Handler).
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, input, prompt)

    async def request_approval(self, action_desc: str) -> Tuple[bool, Optional[str]]:
        """
        Pause execution and ask for human approval.
        Returns (approved, modified_instruction).
        """
        # Auto-classify risk
        assessment = self.detector.assess(action_desc)

        if assessment.level in (RiskLevel.SAFE, RiskLevel.LOW):
            logger.debug("Action auto-approved (risk=%s): %s", assessment.level.value, action_desc[:80])
            return True, None

        # Gate: pause and ask the human
        logger.info("HITL gate triggered (risk=%s): %s", assessment.level.value, assessment.category)
        
        risk_str = f"{assessment.category}  (Risk: {assessment.level.value.upper()})"

        if self._gui_callback:
            # Delegate to GUI
            approved, modification = await self._gui_callback(action_desc, risk_str)
            if approved:
                self._approval_count += 1
            else:
                self._denial_count += 1
            return approved, modification

        terminal.print_hitl_prompt(
            action_desc=action_desc,
            risk_category=f"{assessment.category}  (Risk: {assessment.level.value.upper()})",
        )

        while True:
            response = await self._async_input("\n  🛡️  Approve? [Y]es / [N]o / [M]odify: ")
            response = response.strip().lower()

            if response in ("y", "yes", ""):
                self._approval_count += 1
                terminal.print_success("Action APPROVED by human operator.")
                return True, None

            elif response in ("n", "no"):
                self._denial_count += 1
                terminal.print_warning("Action DENIED by human operator.")
                return False, None

            elif response in ("m", "modify"):
                modification = await self._async_input("  ✏️  Enter modified instruction: ")
                self._approval_count += 1
                terminal.print_success(f"Action MODIFIED: {modification}")
                return True, modification.strip()

            else:
                terminal.print_error("Invalid input. Please type Y, N, or M.")

    @property
    def stats(self) -> dict[str, int]:
        return {"approved": self._approval_count, "denied": self._denial_count}


# Singleton
hitl = HITLController()
