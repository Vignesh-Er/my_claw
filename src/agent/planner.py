"""
MY_CLAW MAX PRO — Goal Planner

Upgraded with:
- Plan structure validation (ensure id, goal, dependencies)
- Rich table display of plan in TUI
- Uses fallback model option for structured reasoning
"""

import logging
from typing import List, Dict, Any
from src.inference.engine import engine
from src.inference.parser import JSONParser
from src.ui import terminal

logger = logging.getLogger(__name__)

PLANNER_PROMPT = """You are the Goal Planner for MY_CLAW.
Your task is to take a complex user request and break it down into a sequence of concrete, achievable sub-goals.

User Request: {task}

Analyze the request and provide a JSON plan with the following structure:
{{
  "thought": "Briefly explain your planning logic...",
  "steps": [
    {{
      "id": 1,
      "goal": "First sub-goal description",
      "dependencies": []
    }},
    {{
      "id": 2,
      "goal": "Second sub-goal description",
      "dependencies": [1]
    }}
  ]
}}

RULES:
- Keep the plan focused and avoid unnecessary steps.
- Each step must have: id (int), goal (string), dependencies (list of int).
- Use 1-5 steps for simple tasks, up to 10 for complex ones.
- Dependencies are step IDs that must complete before this step.
- Respond with ONLY the JSON. No extra text.
"""


class Planner:
    """Decomposes complex tasks into validated sub-goals."""

    def __init__(self):
        self.parser = JSONParser()

    def _validate_plan(self, steps: List[Dict]) -> List[Dict]:
        """Validate and normalize the plan structure."""
        validated = []
        for i, step in enumerate(steps):
            validated.append({
                "id": step.get("id", i + 1),
                "goal": step.get("goal", f"Step {i + 1}"),
                "dependencies": step.get("dependencies", []),
            })
        return validated

    async def create_plan(self, task: str) -> List[Dict[str, Any]]:
        """Generate a multi-step plan for the given task."""
        logger.info(f"Generating plan for task: {task}")

        messages = [
            {"role": "system", "content": PLANNER_PROMPT.format(task=task)}
        ]

        try:
            response = await engine.generate(messages, use_fallback=False, temperature=0.5)
            data = self.parser.parse(response)

            thought = data.get("thought", "Planning...")
            steps = data.get("steps", [])

            if not steps:
                logger.warning("Planner returned empty steps, falling back to single step")
                return [{"id": 1, "goal": task, "dependencies": []}]

            validated = self._validate_plan(steps)
            logger.info(f"Planner thought: {thought}")
            logger.info(f"Generated {len(validated)} validated steps.")

            # Display the plan in TUI
            terminal.print_plan(validated, task)

            return validated
        except Exception as e:
            logger.error(f"Planning failed: {e}")
            return [{"id": 1, "goal": task, "dependencies": []}]


planner = Planner()
