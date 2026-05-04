import asyncio
import logging
import threading
from typing import Any, Callable, Dict, List
import copy

logger = logging.getLogger(__name__)

class EventBus:
    """
    Centralized Publisher/Subscriber event bus for MY_CLAW.
    Decouples the ReAct backend, Safety subsystems, and GUI.
    """

    def __init__(self):
        self._subscribers: Dict[str, List[Callable[[str, Any], None]]] = {}
        self._loop = None
        self._lock = threading.Lock()

    def _get_loop(self):
        if self._loop is None:
            try:
                self._loop = asyncio.get_running_loop()
            except RuntimeError:
                pass
        return self._loop

    def subscribe(self, event_type: str, callback: Callable[[str, Any], None]) -> None:
        """Register a callback for a specific event type, or '*' for all events."""
        with self._lock:
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            self._subscribers[event_type].append(callback)

    def publish(self, event_type: str, data: Any = None) -> None:
        """Publish an event to all registered subscribers."""
        with self._lock:
            subs = self._subscribers.get(event_type, []) + self._subscribers.get("*", [])
            subs = list(subs) # Copy to prevent concurrent modification
        
        # Deep copy data if it's a dict or list to prevent cross-thread mutation
        if isinstance(data, (dict, list)):
            try:
                safe_data = copy.deepcopy(data)
            except Exception:
                safe_data = data
        else:
            safe_data = data

        for callback in subs:
            try:
                callback(event_type, safe_data)
            except Exception as e:
                logger.error(f"Error in event subscriber for {event_type}: {e}")

# Singleton
event_bus = EventBus()
