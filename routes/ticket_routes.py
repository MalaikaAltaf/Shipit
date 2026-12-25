from datetime import datetime, timedelta, timezone
import random
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from auth import get_current_user_id
from database import get_db
from engine import pm_engine, sandbox_runner, scenario_generator
from engine.scenarios_seed import ensure_curated_scenarios
import models
import schemas


def get_owned_ticket(ticket_id: UUID, user_id: UUID, db: Session):
    ticket = db.scalar(
        select(models.Ticket)
        .where(models.Ticket.id == ticket_id, models.Ticket.user_id == user_id)
        .options(selectinload(models.Ticket.scenario))
    )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def serialize_ticket(ticket: models.Ticket) -> schemas.TicketResponse:
    scenario = ticket.scenario
    hidden_constraints = (scenario.hidden_constraints if scenario else []) or []
    discovered = ticket.discovered_constraints or []
    return schemas.TicketResponse(
        id=ticket.id,
        scenario_id=ticket.scenario_id,
        title=ticket.title,
        description=ticket.description,
        difficulty=ticket.difficulty,
        track=scenario.track if scenario else "api_design",
        status=ticket.status,
        starter_code=scenario.starter_code if scenario else None,
        clarification_hints=(scenario.clarification_hints if scenario else []) or [],
        discovered_count=len(discovered),
        total_constraints=len(hidden_constraints),
        created_at=ticket.created_at,
    )


router = APIRouter(prefix="/v1", tags=["tickets"])


@router.get("/scenarios", response_model=List[schemas.ScenarioSummary])
def list_scenarios(
    track: str | None = None,
    difficulty: str | None = None,
    db: Session = Depends(get_db),
):
    """List all verified curated and generated scenarios."""
    ensure_curated_scenarios(db)
    query = select(models.Scenario).where(models.Scenario.verified.is_(True))
    if track:
        query = query.where(models.Scenario.track == track)
    if difficulty:
        query = query.where(models.Scenario.difficulty == difficulty)
    return db.scalars(query.order_by(models.Scenario.created_at.asc())).all()


VALID_TRACKS = {"api_design", "bugfix_async", "database", "security", "refactor"}
VALID_DIFFICULTIES = {"junior", "mid"}


@router.post(
    "/scenarios/generate",
    response_model=schemas.ScenarioGenerateResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_custom_scenario(
    payload: schemas.ScenarioGenerateRequest,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Generate a brand-new ticket with Gemini, verify it in Modal, and assign it to the user."""
    if payload.track not in VALID_TRACKS:
        raise HTTPException(status_code=422, detail=f"Track must be one of {sorted(VALID_TRACKS)}")
    if payload.difficulty not in VALID_DIFFICULTIES:
        raise HTTPException(status_code=422, detail=f"Difficulty must be one of {sorted(VALID_DIFFICULTIES)}")

    # Guardrail: max 5 dynamically generated tickets per user per hour
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    recent_generated = db.scalar(
        select(func.count(models.Ticket.id))
        .join(models.Scenario, models.Ticket.scenario_id == models.Scenario.id)
        .where(
            models.Ticket.user_id == user_id,
            models.Scenario.source == "generated",
            models.Ticket.created_at >= one_hour_ago,
        )
    ) or 0
    if recent_generated >= 5:
        raise HTTPException(
            status_code=429,
            detail="You have reached the hourly limit (5) for AI-generated tickets. Try a curated track or check back soon.",
        )

    try:
        scenario_data, verification_stats = scenario_generator.generate_and_verify_scenario(
            domain=payload.domain,
            track=payload.track,
            difficulty=payload.difficulty,
        )
    except scenario_generator.ScenarioGenerationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    db_scenario = models.Scenario(**scenario_data)
    db.add(db_scenario)
    db.flush()

    db_ticket = models.Ticket(
        user_id=user_id,
        scenario_id=db_scenario.id,
        title=db_scenario.title,
        description=db_scenario.public_description,
        hidden_criteria=db_scenario.rubric_config or {},
        discovered_constraints=[],
        difficulty=db_scenario.difficulty,
        status="open",
    )
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)
    db_ticket.scenario = db_scenario

    return schemas.ScenarioGenerateResponse(
        ticket=serialize_ticket(db_ticket),
        verification=schemas.VerificationSummary(**verification_stats),
    )


@router.post("/tickets", response_model=schemas.TicketResponse, status_code=status.HTTP_201_CREATED)
def request_new_ticket(
    scenario: str | None = None,
    scenario_id: UUID | None = None,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Create a new ticket for the student from a verified scenario."""
    scenarios = ensure_curated_scenarios(db)
    chosen = None
    if scenario_id is not None:
        chosen = db.scalar(select(models.Scenario).where(models.Scenario.id == scenario_id))
    elif scenario:
        chosen = db.scalar(select(models.Scenario).where(models.Scenario.slug == scenario))
    else:
        chosen = random.choice(scenarios)

    if chosen is None:
        raise HTTPException(status_code=404, detail="Unknown ticket scenario")

    db_ticket = models.Ticket(
        user_id=user_id,
        scenario_id=chosen.id,
        title=chosen.title,
        description=chosen.public_description,
        hidden_criteria=chosen.rubric_config or {},
        discovered_constraints=[],
        difficulty=chosen.difficulty,
        status="open",
    )
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)
    db_ticket.scenario = chosen
    return serialize_ticket(db_ticket)


@router.get("/tickets/{ticket_id}", response_model=schemas.TicketResponse)
def get_ticket(
    ticket_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get details of a specific ticket including starter code and hints."""
    ticket = get_owned_ticket(ticket_id, user_id, db)
    return serialize_ticket(ticket)


@router.post(
    "/tickets/{ticket_id}/clarifications",
    response_model=schemas.ClarificationResponse,
    status_code=status.HTTP_201_CREATED,
)
def ask_clarification(
    ticket_id: UUID,
    clarification: schemas.ClarificationCreate,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Ask the stateful Gemini PM engine a clarifying question about a ticket."""
    ticket = get_owned_ticket(ticket_id, user_id, db)
    scenario = ticket.scenario
    if scenario is None:
        ensure_curated_scenarios(db)
        scenario = db.scalar(select(models.Scenario).where(models.Scenario.title == ticket.title))
        if scenario is not None:
            ticket.scenario_id = scenario.id

    prior_messages = (
        db.query(models.Clarification)
        .filter(models.Clarification.ticket_id == ticket_id)
        .order_by(models.Clarification.created_at)
        .all()
    )
    history = [{"role": m.role, "message": m.message} for m in prior_messages]
    already_discovered = list(ticket.discovered_constraints or [])

    student_msg = models.Clarification(ticket_id=ticket_id, role="student", message=clarification.message)
    db.add(student_msg)

    if scenario is not None:
        pm_result = pm_engine.answer_clarifying_question(
            scenario=scenario,
            history=history,
            question=clarification.message,
            already_discovered=already_discovered,
        )
        reply_text = pm_result.reply
        newly_discovered = pm_result.newly_discovered_constraint_ids
        pm_uncertain = pm_result.pm_uncertain
        if newly_discovered:
            ticket.discovered_constraints = list(dict.fromkeys(already_discovered + newly_discovered))
        total_constraints = len(scenario.hidden_constraints or [])
    else:
        reply_text = "I'm not sure which scenario this ticket belongs to."
        newly_discovered = []
        pm_uncertain = True
        total_constraints = 0

    pm_msg = models.Clarification(ticket_id=ticket_id, role="pm_engine", message=reply_text)
    db.add(pm_msg)
    db.commit()
    db.refresh(pm_msg)

    return schemas.ClarificationResponse(
        id=pm_msg.id,
        role=pm_msg.role,
        message=pm_msg.message,
        created_at=pm_msg.created_at,
        discovered_count=len(ticket.discovered_constraints or []),
        total_constraints=total_constraints,
        newly_discovered=newly_discovered,
        pm_uncertain=pm_uncertain,
    )


@router.get("/tickets/{ticket_id}/clarifications", response_model=List[schemas.ClarificationResponse])
def get_clarifications(
    ticket_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get the full thread of questions and answers for a ticket."""
    get_owned_ticket(ticket_id, user_id, db)
    clarifications = (
        db.query(models.Clarification)
        .filter(models.Clarification.ticket_id == ticket_id)
        .order_by(models.Clarification.created_at)
        .all()
    )
    return clarifications


@router.post("/tickets/{ticket_id}/dry-run", response_model=schemas.DryRunResponse)
def dry_run_public_tests(
    ticket_id: UUID,
    payload: schemas.DryRunCreate,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Run the ticket's public starter tests against the user's code in Modal Cloud Sandbox."""
    ticket = get_owned_ticket(ticket_id, user_id, db)
    if ticket.scenario is None:
        raise HTTPException(status_code=400, detail="This ticket does not have a runnable test suite.")

    try:
        result = sandbox_runner.run_in_modal_sandbox(
            code_text=payload.code_text,
            tests_text=ticket.scenario.public_tests,
            run_static=False,
        )
    except sandbox_runner.SandboxError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return schemas.DryRunResponse(
        import_ok=result.get("import_ok", False),
        import_error=result.get("import_error"),
        tests_passed=result.get("tests_passed", 0),
        tests_total=result.get("tests_total", 0),
        tests=[schemas.DryRunTestItem(**t) for t in result.get("tests", [])],
    )
