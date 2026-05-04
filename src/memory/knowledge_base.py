import json
import logging
import math
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

import numpy as np
from src.config import settings

logger = logging.getLogger(__name__)

@dataclass
class KnowledgeTip:
    """A single piece of advice extracted from human interaction."""
    content: str
    embedding: List[float] = field(default_factory=list)
    source_task: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    use_count: int = 0

    def to_dict(self) -> dict:
        return {
            "content": self.content,
            "embedding": self.embedding,
            "source_task": self.source_task,
            "timestamp": self.timestamp,
            "use_count": self.use_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'KnowledgeTip':
        return cls(
            content=data["content"],
            embedding=data.get("embedding", []),
            source_task=data.get("source_task", ""),
            timestamp=data.get("timestamp", datetime.now().isoformat()),
            use_count=data.get("use_count", 0),
        )

class AdaptiveKnowledgeBase:
    """
    Manages local semantic memory of human corrections and tips.
    Uses sentence-transformers for local, offline embeddings.
    """

    def __init__(self):
        self._path = Path(settings.memory.knowledge_base_path)
        self._tips: List[KnowledgeTip] = []
        self._model = None  # Lazy load sentence-transformers
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            with self._path.open("r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        self._tips.append(KnowledgeTip.from_dict(json.loads(line)))
            logger.info(f"Loaded {len(self._tips)} knowledge tips.")
        except Exception as e:
            logger.error(f"Failed to load knowledge base: {e}")

    def _lazy_load_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(settings.memory.embedding_model)
                logger.info(f"Loaded embedding model: {settings.memory.embedding_model}")
            except Exception as e:
                logger.error(f"Failed to load sentence-transformers: {e}")
                raise e

    def _get_embedding(self, text: str) -> List[float]:
        self._lazy_load_model()
        embedding = self._model.encode(text)
        return embedding.tolist()

    def add_tip(self, content: str, source_task: str = ""):
        """Add a new tip with local embedding."""
        try:
            embedding = self._get_embedding(content)
            tip = KnowledgeTip(content=content, embedding=embedding, source_task=source_task)
            with self._lock:
                self._tips.append(tip)
                self._save_all()
            logger.info(f"Added new knowledge tip: {content[:50]}...")
        except Exception as e:
            logger.error(f"Failed to add knowledge tip: {e}")

    def update_tip(self, index: int, new_content: str):
        """Update an existing tip by index."""
        try:
            with self._lock:
                if 0 <= index < len(self._tips):
                    self._tips[index].content = new_content
                    self._tips[index].embedding = self._get_embedding(new_content)
                    self._tips[index].timestamp = datetime.now().isoformat()
                    self._save_all()
                    logger.info(f"Updated knowledge tip {index}")
        except Exception as e:
            logger.error(f"Failed to update tip: {e}")

    def delete_tip(self, index: int):
        """Delete a tip by index."""
        try:
            with self._lock:
                if 0 <= index < len(self._tips):
                    del self._tips[index]
                    self._save_all()
                    logger.info(f"Deleted knowledge tip {index}")
        except Exception as e:
            logger.error(f"Failed to delete tip: {e}")

    def _save_all(self):
        """Save entire KB to disk, overwriting existing."""
        try:
            self._path.parent.mkdir(exist_ok=True, parents=True)
            with self._path.open("w", encoding="utf-8") as f:
                for tip in self._tips:
                    f.write(json.dumps(tip.to_dict()) + "\n")
        except Exception as e:
            logger.error(f"Failed to save KB: {e}")

    async def get_relevant_tips(self, query: str, top_k: int = 3) -> List[str]:
        """Retrieve relevant tips via cosine similarity."""
        with self._lock:
            if not self._tips:
                return []
            tips_copy = list(self._tips)

        try:
            query_emb = self._get_embedding(query)
            
            scored_tips = []
            for tip in tips_copy:
                if not tip.embedding:
                    continue
                
                # Cosine similarity
                sim = np.dot(query_emb, tip.embedding) / (np.linalg.norm(query_emb) * np.linalg.norm(tip.embedding))
                scored_tips.append((sim, tip))
            
            scored_tips.sort(key=lambda x: x[0], reverse=True)
            
            results = []
            for sim, tip in scored_tips[:top_k]:
                if sim >= settings.memory.similarity_threshold:
                    tip.use_count += 1
                    results.append(tip.content)
            
            return results
        except Exception as e:
            logger.error(f"Knowledge retrieval failed: {e}")
            return []

# Singleton
knowledge_base = AdaptiveKnowledgeBase()
