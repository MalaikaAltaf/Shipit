"""Dynamic on-demand ticket generator with automated Modal verification gate."""

import logging
import os
import re
import uuid
from typing import Literal

from pydantic import BaseModel, Field

from engine import sandbox_runner

logger = logging.getLogger(__name__)


class ScenarioGenerationError(RuntimeError):
    """Raised when a generated scenario cannot be produced or fails sandbox verification."""


class HiddenConstraintItem(BaseModel):
    id: str = Field(description="Short snake_case identifier, e.g. 'inclusive_bounds'")
    label: str = Field(description="Short human-readable requirement label")
    detail: str = Field(description="Exact requirement detail the PM will reveal when asked")
    category: str = Field(description="e.g. API Contract, Validation, Security, Performance, Database")


class GeneratedScenarioBundle(BaseModel):
    title: str = Field(description="Concise realistic Jira ticket title (5-10 words)")
    public_description: str = Field(
        description="2-3 sentence deliberately ambiguous PM ticket description that leaves 3-4 edge cases unstated"
    )
    starter_code: str = Field(
        description="Complete runnable Python FastAPI file defining `app = FastAPI(...)` with the bug or missing feature"
    )
    reference_solution: str = Field(
        description="Complete runnable Python FastAPI file defining `app = FastAPI(...)` that passes 100% of hidden_tests"
    )
    public_tests: str = Field(
        description="1-2 simple pytest tests importing `app` from `app` and using `TestClient(app)`"
    )
    hidden_tests: str = Field(
        description="4-5 thorough pytest tests importing `app` from `app` (or `import app as module`) covering all hidden constraints"
    )
    hidden_constraints: list[HiddenConstraintItem] = Field(min_length=3, max_length=5)
    non_goals: list[str] = Field(min_length=2, max_length=4)
    clarification_hints: list[str] = Field(min_length=2, max_length=4)


TrackType = Literal["api_design", "bugfix_async", "database", "security", "refactor"]
DifficultyType = Literal["junior", "mid"]


def _build_generation_prompt(
    domain: str,
    track: str,
    difficulty: str,
    prior_failure: str | None = None,
) -> str:
    retry_note = ""
    if prior_failure:
        retry_note = f"""
IMPORTANT — YOUR PREVIOUS GENERATION FAILED AUTOMATED SANDBOX VERIFICATION:
{prior_failure}
Fix the starter_code, reference_solution, and hidden_tests so that:
1. starter_code imports cleanly and FAILS at least 1 hidden test.
2. reference_solution imports cleanly and PASSES 100% of hidden_tests.
"""

    return f"""Design a brand-new, realistic backend engineering ticket for a {difficulty}-level Python/FastAPI developer.

DOMAIN: {domain}
TRACK: {track}
DIFFICULTY: {difficulty}

STRICT TECHNICAL RULES (the code will be executed in an isolated Python 3.11 + FastAPI + pytest + httpx sandbox with NO internet):
1. Only use Python standard library (e.g. sqlite3, time, datetime, uuid, hmac, hashlib) + fastapi + pydantic + httpx + pytest. Do NOT import third-party packages like redis, celery, jwt, sqlalchemy, or requests.
2. Both `starter_code` and `reference_solution` MUST define a FastAPI instance named `app = FastAPI(title="...", version="1.0.0")`.
3. `starter_code` MUST be valid, importable Python with at least one working route, and MUST fail at least 1 test in `hidden_tests`.
4. `reference_solution` MUST pass 100% of both `public_tests` and `hidden_tests`.
5. Keep all state in memory (Python dict/list or `sqlite3.connect(":memory:", check_same_thread=False)`) and reset mutable state inside `setup_function()` in tests so tests are deterministic and order-independent.
6. `public_description` should sound like a realistic, slightly vague PM/Jira ticket — do NOT list all exact status codes or edge cases there; put those in `hidden_constraints`.
7. `clarification_hints` should nudge a junior engineer on *what to ask*, without giving away exact answers.
8. Return ONLY valid JSON matching the schema.
{retry_note}
"""


def _verify_bundle_in_modal(bundle: GeneratedScenarioBundle) -> tuple[bool, str, dict]:
    """Run the automated Modal Verification Gate on reference_solution and starter_code."""
    ref_result = sandbox_runner.run_in_modal_sandbox(
        code_text=bundle.reference_solution,
        tests_text=bundle.hidden_tests,
        run_static=False,
    )
    if not ref_result.get("import_ok"):
        return False, f"reference_solution failed to import: {ref_result.get('import_error')}", {}

    ref_total = ref_result.get("tests_total", 0)
    ref_passed = ref_result.get("tests_passed", 0)
    if ref_total < 2 or ref_passed != ref_total:
        failing = [t for t in ref_result.get("tests", []) if not t.get("passed")]
        summary = "; ".join(f"{t['name']}: {(t.get('error') or '')[-250:]}" for t in failing[:3])
        return False, f"reference_solution passed {ref_passed}/{ref_total} hidden tests. Failures: {summary}", {}

    if not isinstance(ref_result.get("openapi_spec"), dict) or not ref_result["openapi_spec"].get("paths"):
        return False, "reference_solution did not expose valid OpenAPI paths.", {}

    starter_result = sandbox_runner.run_in_modal_sandbox(
        code_text=bundle.starter_code,
        tests_text=bundle.hidden_tests,
        run_static=False,
    )
    if not starter_result.get("import_ok"):
        return False, f"starter_code failed to import: {starter_result.get('import_error')}", {}

    starter_total = starter_result.get("tests_total", 0)
    starter_passed = starter_result.get("tests_passed", 0)
    if starter_total == 0 or starter_passed >= starter_total:
        return False, f"starter_code already passed {starter_passed}/{starter_total} hidden tests (must fail at least 1).", {}

    return True, "verified", {
        "reference_tests_passed": ref_passed,
        "reference_tests_total": ref_total,
        "starter_tests_failed": starter_total - starter_passed,
    }


def _slugify(track: str, title: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32]
    return f"gen-{track}-{clean}-{uuid.uuid4().hex[:6]}"


def generate_and_verify_scenario(
    domain: str,
    track: str,
    difficulty: str,
    max_attempts: int = 2,
) -> tuple[dict, dict]:
    """Generate a dynamic scenario via Gemini and verify it in Modal before returning."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ScenarioGenerationError("GEMINI_API_KEY is required for dynamic scenario generation.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    prior_failure: str | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=_build_generation_prompt(domain, track, difficulty, prior_failure),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GeneratedScenarioBundle,
                    temperature=0.5,
                ),
            )
            bundle = GeneratedScenarioBundle.model_validate_json(response.text)
        except Exception as exc:
            logger.exception("Gemini scenario generation attempt %s failed", attempt)
            prior_failure = f"JSON generation error: {exc}"
            continue

        try:
            ok, reason, stats = _verify_bundle_in_modal(bundle)
        except sandbox_runner.SandboxError as exc:
            raise ScenarioGenerationError(f"Cloud sandbox verification unavailable: {exc}") from exc

        if ok:
            scenario_payload = {
                "slug": _slugify(track, bundle.title),
                "source": "generated",
                "track": track,
                "difficulty": difficulty,
                "title": bundle.title,
                "public_description": bundle.public_description,
                "starter_code": bundle.starter_code,
                "public_tests": bundle.public_tests,
                "hidden_tests": bundle.hidden_tests,
                "hidden_constraints": [c.model_dump() for c in bundle.hidden_constraints],
                "non_goals": bundle.non_goals,
                "clarification_hints": bundle.clarification_hints,
                "rubric_config": {"rubric": "generic-contract:1"},
                "verified": True,
            }
            stats["attempts_used"] = attempt
            return scenario_payload, stats

        logger.warning("Generated scenario failed Modal verification on attempt %s: %s", attempt, reason)
        prior_failure = reason

    raise ScenarioGenerationError(
        "Could not verify a brand-new scenario after retries. Please try again or pick a curated track."
    )
