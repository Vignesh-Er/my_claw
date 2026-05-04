from __future__ import annotations
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

class InferenceSettings(BaseModel):
    primary_model: str = "gemma4:e4b"
    fallback_model: str = "qwen3:4b"
    ollama_url: str = "http://localhost:11434"
    context_window: int = 8192
    temperature_tools: float = 0.1
    temperature_planning: float = 0.5
    max_retries: int = 3
    streaming_enabled: bool = True

class AgentSettings(BaseModel):
    max_steps_simple: int = 15
    max_steps_moderate: int = 30
    max_steps_complex: int = 60
    timeout_per_step: int = 60
    enable_planner: bool = True
    enable_memory: bool = True

class SafetySettings(BaseModel):
    command_allowlist_path: str = "config/allowlist.yaml"
    hitl_enabled: bool = True
    dry_run_mode: bool = False
    max_output_chars: int = 8000
    resource_limit_cpu_seconds: int = 30
    resource_limit_memory_mb: int = 512
    auto_degrade_vram: bool = True

class MemorySettings(BaseModel):
    knowledge_base_path: str = "state/knowledge_base.jsonl"
    embedding_model: str = "all-MiniLM-L6-v2"
    similarity_threshold: float = 0.7
    max_tips_per_query: int = 3

class UISettings(BaseModel):
    show_thinking: bool = True
    show_observations: bool = True
    truncate_output: int = 1000
    color_theme: str = "dark"

class Settings(BaseSettings):
    inference: InferenceSettings = Field(default_factory=InferenceSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    safety: SafetySettings = Field(default_factory=SafetySettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    ui: UISettings = Field(default_factory=UISettings)

    @classmethod
    def load(cls, config_path: str = "config.yaml") -> Settings:
        path = Path(config_path)
        if not path.exists():
            return cls()
        
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        return cls(**data)

# Singleton instance
settings = Settings.load()
