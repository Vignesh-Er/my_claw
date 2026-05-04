import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class SessionStore:
    """
    Handles persistence of agent sessions.
    Saves state to state/sessions/
    """

    def __init__(self, storage_dir: str = "state/sessions"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True, parents=True)

    def save_session(self, session_id: str, state: Dict[str, Any]):
        """Save session state to a JSON file."""
        path = self.storage_dir / f"{session_id}.json"
        try:
            state["last_updated"] = datetime.now().isoformat()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            logger.info(f"Session {session_id} saved to {path}")
        except Exception as e:
            logger.error(f"Failed to save session {session_id}: {e}")

    def load_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Load session state from a JSON file."""
        path = self.storage_dir / f"{session_id}.json"
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load session {session_id}: {e}")
            return None

    def list_sessions(self) -> list[str]:
        """List all saved session IDs."""
        return [f.stem for f in self.storage_dir.glob("*.json")]

# Singleton
session_store = SessionStore()
