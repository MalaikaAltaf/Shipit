"""Stateful Gemini-powered Product Manager engine & Ambiguity Discovery scorer."""

import json
import logging
import os
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class PMReply(BaseModel):
    reply: str = Field(description="Concise, realistic Product Manager response in Slack/Jira tone.")
    newly_discovered_constraint_ids: list[str] = Field(
        default_factory=list,
        description="IDs from hidden_constraints that the engineer's question meaningfully asked about or uncovered.",
    )
    is_out_of_scope: bool = Field(
        default=False,
        description="True if the engineer asked about something explicitly listed in non_goals.",
    )
    pm_uncertain: bool = Field(
        default=False,
        description="True if the question is a pure technical implementation detail the PM would defer to the engineer.",
    )


def _build_pm_system_prompt(scenario, already_discovered: list[str]) -> str:
    constraints_json = json.dumps(scenario.hidden_constraints or [], indent=2)
    non_goals_json = json.dumps(scenario.non_goals or [], indent=2)
    return f"""You are a realistic, helpful Product Manager at a software company talking to a junior backend engineer in a ticket clarification thread.

TICKET TITLE: {scenario.title}
PUBLIC DESCRIPTION: {scenario.public_description}

HIDDEN REQUIREMENTS (ONLY reveal a requirement when the engineer specifically asks about that topic, edge case, or behavior — do NOT dump all hidden requirements at once):
{constraints_json}

OUT OF SCOPE / NON-GOALS (push back politely if asked):
{non_goals_json}

ALREADY DISCOVERED CONSTRAINT IDS: {json.dumps(already_discovered)}

RULES:
1. Be concise (2-4 sentences max), friendly, and realistic like a real PM on Slack/Jira.
2. Answer product, behavior, API contract, and edge-case questions accurately using HIDDEN REQUIREMENTS.
3. NEVER write code or dictate Python implementation syntax. If asked pure code-implementation questions, set pm_uncertain=true and tell them to use their engineering judgment.
4. Only include a constraint's `id` in `newly_discovered_constraint_ids` if the engineer's latest question genuinely asked about or surfaced that constraint (and it is not already in ALREADY DISCOVERED CONSTRAINT IDS).
5. Return ONLY valid JSON matching the requested schema.
"""


def _deterministic_fallback(scenario, question: str, already_discovered: list[str]) -> PMReply:
    """Offline fallback used only when GEMINI_API_KEY is unset (e.g., unit tests)."""
    q = question.lower()
    matched_details = []
    newly_discovered = []
    for item in scenario.hidden_constraints or []:
        cid = item.get("id", "")
        haystack = f"{cid} {item.get('label', '')} {item.get('detail', '')}".lower()
        tokens = [t for t in haystack.replace("_", " ").replace("/", " ").split() if len(t) > 3]
        if any(tok in q for tok in tokens):
            matched_details.append(item.get("detail", ""))
            if cid and cid not in already_discovered:
                newly_discovered.append(cid)

    if matched_details:
        return PMReply(
            reply=" ".join(matched_details),
            newly_discovered_constraint_ids=newly_discovered,
            is_out_of_scope=False,
            pm_uncertain=False,
        )

    for ng in scenario.non_goals or []:
        ng_tokens = [t for t in ng.lower().split() if len(t) > 4]
        if any(tok in q for tok in ng_tokens):
            return PMReply(
                reply=ng,
                newly_discovered_constraint_ids=[],
                is_out_of_scope=True,
                pm_uncertain=False,
            )

    return PMReply(
        reply="I'm not completely sure about that implementation detail. Use your best engineering judgment or focus on the user-facing behavior.",
        newly_discovered_constraint_ids=[],
        is_out_of_scope=False,
        pm_uncertain=True,
    )


def answer_clarifying_question(
    scenario,
    history: list[dict[str, str]],
    question: str,
    already_discovered: list[str],
) -> PMReply:
    """Answer a junior engineer's clarifying question using stateful Gemini PM."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _deterministic_fallback(scenario, question, already_discovered)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

        transcript_lines = []
        for msg in history[-12:]:
            speaker = "Engineer" if msg["role"] == "student" else "PM"
            transcript_lines.append(f"{speaker}: {msg['message']}")
        transcript_lines.append(f"Engineer: {question}")
        user_prompt = "Conversation so far:\n" + "\n".join(transcript_lines)

        response = client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=_build_pm_system_prompt(scenario, already_discovered),
                response_mime_type="application/json",
                response_schema=PMReply,
                temperature=0.2,
            ),
        )
        parsed = PMReply.model_validate_json(response.text)
        valid_ids = {c.get("id") for c in (scenario.hidden_constraints or [])}
        parsed.newly_discovered_constraint_ids = [
            cid for cid in parsed.newly_discovered_constraint_ids
            if cid in valid_ids and cid not in already_discovered
        ]
        return parsed
    except Exception:
        logger.exception("Gemini PM call failed; falling back to deterministic responder")
        return _deterministic_fallback(scenario, question, already_discovered)


def grade_ambiguity_discovery(
    hidden_constraints: list[dict[str, Any]],
    discovered_ids: list[str],
    question_count: int,
) -> tuple[int, dict[str, Any]]:
    """Score how thoroughly the engineer uncovered hidden requirements before coding."""
    discovered_set = set(discovered_ids or [])
    total = len(hidden_constraints or [])
    if total == 0:
        return 100, {"discovered": 0, "total": 0, "question_count": question_count, "items": []}

    items = []
    found_count = 0
    for constraint in hidden_constraints:
        cid = constraint.get("id", "")
        found = cid in discovered_set
        if found:
            found_count += 1
        items.append({
            "id": cid,
            "label": constraint.get("label", cid),
            "category": constraint.get("category", "Requirement"),
            "status": "pass" if found else "missed",
            "detail": constraint.get("detail", ""),
        })

    score = round(100 * found_count / total)
    return score, {
        "discovered": found_count,
        "total": total,
        "question_count": question_count,
        "items": items,
    }
