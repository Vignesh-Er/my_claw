"""
MY_CLAW MAX PRO — Robust JSON Parser

Upgraded with:
- Qwen3 <think>...</think> tag stripping before parsing
- Tier 4: partial JSON reconstruction (auto-close missing braces)
- Better error diagnostics
"""

import json
import re
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class JSONParser:
    """
    Robust JSON parser for LLM outputs.
    Tier 1: Direct parse
    Tier 2: Markdown block extraction
    Tier 3: Regex-based extraction + cleaning
    Tier 4: Partial JSON reconstruction
    """

    @staticmethod
    def _strip_thinking_tags(content: str) -> str:
        """Strip Qwen3 <think>...</think> blocks and return the remaining content."""
        # Remove <think>...</think> blocks (may be multi-line)
        stripped = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
        return stripped.strip()

    @staticmethod
    def _extract_thinking(content: str) -> Optional[str]:
        """Extract reasoning from <think> tags if present."""
        match = re.search(r"<think>(.*?)</think>", content, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None

    @staticmethod
    def parse(content: str) -> Dict[str, Any]:
        """
        Attempt to parse JSON from the given string using 4 tiers of extraction.
        Automatically strips Qwen3 thinking tags before parsing.
        """
        if not content or not content.strip():
            raise ValueError("Empty response content")

        # Extract thinking for logging (before stripping)
        thinking = JSONParser._extract_thinking(content)
        if thinking:
            logger.debug("Qwen3 thinking: %s", thinking[:200])

        # Strip thinking tags
        content = JSONParser._strip_thinking_tags(content)

        if not content:
            raise ValueError("Response contained only thinking tags, no JSON output")

        # Tier 1: Direct parse
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # Tier 2: Extract from markdown blocks
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Tier 3: Regex-based extraction (find first { and last })
        brace_match = re.search(r"(\{.*\})", content, re.DOTALL)
        if brace_match:
            try:
                # Basic cleaning: remove common LLM trailing commas or comments
                cleaned = brace_match.group(1)
                cleaned = re.sub(r",\s*([\]}])", r"\1", cleaned)  # Remove trailing commas
                cleaned = re.sub(r"//.*$", "", cleaned, flags=re.MULTILINE)  # Remove // comments
                return json.loads(cleaned)
            except json.JSONDecodeError:
                pass

        # Tier 4: Partial JSON reconstruction (auto-close braces)
        brace_start = content.find("{")
        if brace_start != -1:
            partial = content[brace_start:]
            # Remove trailing commas
            partial = re.sub(r",\s*([\]}])", r"\1", partial)
            partial = re.sub(r"//.*$", "", partial, flags=re.MULTILINE)
            # Count open vs close braces and auto-close
            open_braces = partial.count("{") - partial.count("}")
            open_brackets = partial.count("[") - partial.count("]")
            if open_braces > 0 or open_brackets > 0:
                # Try to close missing braces
                partial += '"]' * max(0, open_brackets) + "}" * max(0, open_braces)
                try:
                    result = json.loads(partial)
                    logger.warning("Tier 4: Auto-closed %d braces, %d brackets", open_braces, open_brackets)
                    return result
                except json.JSONDecodeError:
                    pass

        raise ValueError(
            f"Could not parse JSON from response.\n"
            f"  Received ({len(content)} chars): {content[:300]}..."
        )

    @staticmethod
    def extract_thought(content: str) -> Optional[str]:
        """
        Extract 'thought' or 'reasoning' block if present.
        Supports both Qwen3 <think> tags and JSON 'thought' field.
        """
        # Look for <think> tags (Qwen3-style)
        think_match = re.search(r"<think>(.*?)</think>", content, re.DOTALL)
        if think_match:
            return think_match.group(1).strip()

        # Look for <thought> tags
        thought_match = re.search(r"<thought>(.*?)</thought>", content, re.DOTALL)
        if thought_match:
            return thought_match.group(1).strip()

        # Look for "thought" field in JSON
        try:
            data = json.loads(content)
            if isinstance(data, dict) and "thought" in data:
                return data["thought"]
        except:
            pass

        return None
