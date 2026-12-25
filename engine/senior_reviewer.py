"""AI Senior Engineer Code Reviewer powered by Gemini."""

import json
import logging
import os
from typing import Any, Literal

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ReviewComment(BaseModel):
    line: int | None = Field(default=None, description="1-indexed line number in app.py if applicable.")
    severity: Literal["blocker", "suggestion", "nit"] = "suggestion"
    category: str = Field(description="e.g., Error Handling, Security, API Design, Maintainability, Logic")
    title: str = Field(description="Short plain-English title of the finding.")
    explanation: str = Field(description="Friendly mentorship explanation of why this matters in production.")
    suggestion: str = Field(description="Concrete, actionable way to improve or fix it.")


class SeniorReviewOutput(BaseModel):
    summary: str = Field(description="Encouraging 1-2 sentence senior-engineer PR summary.")
    comments: list[ReviewComment] = Field(default_factory=list)


def generate_senior_review(
    scenario_title: str,
    starter_code: str,
    submitted_code: str,
    hidden_constraints: list[dict[str, Any]],
    test_results: list[dict[str, Any]],
    static_findings: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Produce friendly, line-anchored senior engineer PR feedback."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

        numbered_code = "\n".join(
            f"{idx}: {line}" for idx, line in enumerate(submitted_code.splitlines(), start=1)
        )
        prompt = f"""Ticket: {scenario_title}

Hidden requirements:
{json.dumps(hidden_constraints, indent=2)}

Behavioral test results:
{json.dumps(test_results, indent=2)}

Static analysis findings (ruff/bandit/radon):
{json.dumps(static_findings, indent=2)}

Submitted app.py (with line numbers):
```python
{numbered_code}
```
"""
        system_instruction = (
            "You are a kind, practical Senior Backend Engineer reviewing a junior engineer's Pull Request. "
            "Give clear, encouraging, mentorship-style feedback. "
            "Focus on the 2-5 highest-impact issues (failing tests, missing validation, security, readability). "
            "If everything passed cleanly, still give a brief positive summary and at most 1-2 optional suggestions. "
            "Return ONLY valid JSON matching the schema."
        )

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=SeniorReviewOutput,
                temperature=0.2,
            ),
        )
        parsed = SeniorReviewOutput.model_validate_json(response.text)
        return parsed.model_dump()
    except Exception:
        logger.exception("Gemini senior code review failed")
        return None
