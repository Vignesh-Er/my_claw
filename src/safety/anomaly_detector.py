"""
MY_CLAW MAX PRO — Anomaly Detector

Upgraded: Large-output threshold raised (5KB warn, 50KB abort),
better anomaly tracking for profiler summary.
"""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any, List, Optional

from src.ui import terminal

logger = logging.getLogger(__name__)


@dataclass
class AnomalyReport:
    type: str
    reason: str
    confidence: float = 1.0
    timestamp: float = field(default_factory=time.time)
    is_fatal: bool = True


class AnomalyDetector:
    LARGE_OUTPUT_WARN = 5000
    LARGE_OUTPUT_ABORT = 50000

    def __init__(self) -> None:
        self._error_window: list[float] = []
        self._max_errors = 5
        self._time_window = 60
        self._last_output_hash: str = ""
        self._stagnation_count: int = 0
        self._stagnation_threshold: int = 3
        self._anomalies_detected: int = 0
        self._warnings_issued: int = 0
        self._history: List[AnomalyReport] = []

    def check_error(self, error_msg: str) -> bool:
        now = time.time()
        self._error_window.append(now)
        self._error_window = [t for t in self._error_window if now - t < self._time_window]
        if len(self._error_window) >= self._max_errors:
            self._anomalies_detected += 1
            report = AnomalyReport(
                type="ERROR_BURST",
                reason=f"{len(self._error_window)} errors in {self._time_window}s. Latest: {error_msg[:100]}",
                is_fatal=True,
            )
            self._history.append(report)
            self._trigger_alert(report)
            return True
        return False

    def check_output(self, output: str) -> bool:
        output_len = len(output)
        if output_len > self.LARGE_OUTPUT_ABORT:
            self._anomalies_detected += 1
            report = AnomalyReport(type="LARGE_OUTPUT", reason=f"Output too large: {output_len} chars", is_fatal=True)
            self._history.append(report)
            self._trigger_alert(report)
            return True
        if output_len > self.LARGE_OUTPUT_WARN:
            self._warnings_issued += 1
            logger.info("Large output warning: %d chars", output_len)

        current_hash = hashlib.sha256(output.encode()).hexdigest()
        if current_hash == self._last_output_hash:
            self._stagnation_count += 1
        else:
            self._stagnation_count = 0
        self._last_output_hash = current_hash

        if self._stagnation_count >= self._stagnation_threshold:
            self._anomalies_detected += 1
            report = AnomalyReport(type="STAGNATION", reason=f"Output unchanged for {self._stagnation_count} steps", is_fatal=True)
            self._history.append(report)
            self._trigger_alert(report)
            return True
        return False

    def _trigger_alert(self, report: AnomalyReport) -> None:
        if report.is_fatal:
            terminal.print_warning(f"AUTO-PAUSE: {report.type} — {report.reason}")
        logger.warning("Anomaly: %s - %s", report.type, report.reason)

    def reset(self) -> None:
        self._error_window.clear()
        self._last_output_hash = ""
        self._stagnation_count = 0

    @property
    def stats(self) -> dict[str, int]:
        return {"anomalies_detected": self._anomalies_detected, "warnings_issued": self._warnings_issued}


anomaly_detector = AnomalyDetector()
