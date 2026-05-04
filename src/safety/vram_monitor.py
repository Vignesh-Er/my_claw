"""
MY_CLAW MAX PRO — VRAM Monitor with Auto-Degradation

Upgraded with:
- Auto-degradation callback: VRAM >90% → signal engine to switch to fallback
- Recovery detection: VRAM <70% → signal to switch back to primary
- Structured status return for dashboard integration
"""

import subprocess
import logging
from dataclasses import dataclass
from typing import Optional, Tuple
from src.ui import terminal

logger = logging.getLogger(__name__)


@dataclass
class VRAMStatus:
    """Structured VRAM status for dashboard and engine."""
    used_mb: int = 0
    total_mb: int = 0
    usage_pct: float = 0.0
    available: bool = False
    critical: bool = False
    high: bool = False

    @property
    def display(self) -> str:
        if not self.available:
            return "N/A"
        return f"{self.used_mb}MB / {self.total_mb}MB ({self.usage_pct:.1f}%)"


class VRAMMonitor:
    """
    Monitors GPU VRAM usage via nvidia-smi.
    Triggers auto-degradation when memory is critically low.
    """

    CRITICAL_THRESHOLD = 90.0  # % → trigger degradation
    HIGH_THRESHOLD = 75.0      # % → warning
    RECOVERY_THRESHOLD = 70.0  # % → restore primary model

    def __init__(self):
        self._degradation_callback = None
        self._restore_callback = None
        self._is_degraded = False

    def set_callbacks(self, on_degrade=None, on_restore=None):
        """Set callbacks for auto-degradation and recovery."""
        self._degradation_callback = on_degrade
        self._restore_callback = on_restore

    def get_vram_usage(self) -> Tuple[int, int]:
        """Returns (used_mb, total_mb)"""
        try:
            result = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,nounits,noheader"],
                encoding="utf-8"
            )
            used, total = map(int, result.strip().split(","))
            return used, total
        except Exception as e:
            logger.debug(f"Failed to query VRAM: {e}")
            return 0, 0

    def get_status(self) -> VRAMStatus:
        """Get structured VRAM status."""
        used, total = self.get_vram_usage()
        if total == 0:
            return VRAMStatus()

        usage_pct = (used / total) * 100
        return VRAMStatus(
            used_mb=used,
            total_mb=total,
            usage_pct=usage_pct,
            available=True,
            critical=usage_pct > self.CRITICAL_THRESHOLD,
            high=usage_pct > self.HIGH_THRESHOLD,
        )

    def check_and_alert(self) -> Optional[str]:
        """Check VRAM and return a status string. Triggers auto-degradation if needed."""
        status = self.get_status()
        if not status.available:
            return "N/A"

        # Auto-degradation logic
        if status.critical and not self._is_degraded:
            self._is_degraded = True
            terminal.print_warning(f"VRAM CRITICAL: {status.display}. Switching to lighter model.")
            if self._degradation_callback:
                self._degradation_callback()
        elif not status.high and self._is_degraded:
            # Recovery
            self._is_degraded = False
            terminal.print_success(f"VRAM recovered: {status.display}. Restoring primary model.")
            if self._restore_callback:
                self._restore_callback()
        elif status.high and not status.critical:
            logger.info(f"VRAM usage high: {status.display}")

        return status.display


# Singleton
vram_monitor = VRAMMonitor()
