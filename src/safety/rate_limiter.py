import time
import asyncio
import logging
from typing import Dict
from src.config import settings

logger = logging.getLogger(__name__)

class RateLimiter:
    """
    Token Bucket rate limiter to prevent tool spamming.
    Enforces a max number of tool calls per minute.
    """
    def __init__(self, calls_per_minute: int = 30):
        self.capacity = calls_per_minute
        self.tokens = float(self.capacity)
        self.fill_rate = self.capacity / 60.0  # tokens per second
        self.last_update = time.time()
        self._lock = asyncio.Lock()

    async def acquire(self, context_pressure: float = 0.0) -> None:
        """Wait until a token is available. Slows down if pressure > 0.8."""
        # Dynamic rate: if pressure > 80%, reduce capacity/fill_rate by 66%
        active_capacity = self.capacity if context_pressure < 0.8 else max(5, self.capacity // 3)
        active_fill_rate = active_capacity / 60.0
        
        while True:
            async with self._lock:
                now = time.time()
                elapsed = now - self.last_update
                self.tokens = min(active_capacity, self.tokens + elapsed * active_fill_rate)
                self.last_update = now

                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return
            
            # Not enough tokens, wait a bit
            await asyncio.sleep(0.5)

# Singleton initialized to 30 calls/minute (1 every 2s average)
rate_limiter = RateLimiter(calls_per_minute=30)
