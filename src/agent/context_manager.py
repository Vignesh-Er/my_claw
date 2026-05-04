import logging
import tiktoken
from typing import Dict, List, Optional
from src.config import settings

logger = logging.getLogger(__name__)

class ContextManager:
    """
    Manages the agent's message history and context window.
    Trims history to stay within token limits.
    """

    def __init__(self, system_prompt: str):
        self.system_prompt = system_prompt
        self.messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt}
        ]
        self.max_tokens = settings.inference.context_window
        # Use o200k_base for GPT-4o style, or cl100k_base for older ones.
        # Gemma/Qwen have their own tokenizers, but cl100k is a safe proxy for estimation.
        try:
            self.encoder = tiktoken.get_encoding("cl100k_base")
        except:
            self.encoder = None

    def add_message(self, role: str, content: str):
        """Add a message to the history and trim if necessary."""
        self.messages.append({"role": role, "content": content})
        self.trim_history()

    def get_messages(self) -> List[Dict[str, str]]:
        """Return the current message list."""
        return self.messages

    def count_tokens(self, text: str) -> int:
        """Estimate token count."""
        if not self.encoder:
            return len(text) // 4  # Very rough fallback
        return len(self.encoder.encode(text))

    def get_total_tokens(self) -> int:
        """Estimate total tokens in current history."""
        return sum(self.count_tokens(m["content"]) for m in self.messages)

    def trim_history(self):
        """
        Trims history to stay within max_tokens.
        Strategy:
        1. Keep system prompt.
        2. Keep the most recent user prompt.
        3. Remove middle messages (observations/thoughts) until under limit.
        """
        total = self.get_total_tokens()
        if total <= self.max_tokens:
            return

        logger.info(f"Trimming history: {total} tokens exceeds {self.max_tokens}")
        
        # We need to remove at least (total - max_tokens) tokens
        # Keep index 0 (system) and last 2 (current user turn + possibly last response)
        while len(self.messages) > 3 and self.get_total_tokens() > self.max_tokens:
            # Remove from index 1 (the oldest non-system message)
            removed = self.messages.pop(1)
            logger.debug(f"Removed message to save tokens: {removed['content'][:50]}...")

    def reset(self, new_system_prompt: Optional[str] = None):
        """Clear history except system prompt."""
        if new_system_prompt:
            self.system_prompt = new_system_prompt
        self.messages = [
            {"role": "system", "content": self.system_prompt}
        ]
