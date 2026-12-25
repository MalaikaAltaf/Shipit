from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

import models
import schemas
from auth import get_current_user_id
from database import get_db
from engine import api_auditor, review_service, ticket_rubrics
from routes.ticket_routes import get_owned_ticket


router = APIRouter(prefix="/v1/tickets", tags=["submissions"])


def summarize_attempt(submission):
    scores = {review.review_type: review.score for review in submission.reviews}
    return schemas.AttemptSummary(
        id=submission.id,
        status=review_service.visible_status(submission),
        created_at=submission.created_at,
        behavioral_score=scores.get("behavioral_tests"),
        requirements_score=scores.get("ticket_requirements"),
        api_score=scores.get("api_audit"),
        code_score=scores.get("code_review"),
        discovery_score=scores.get("ambiguity_discovery"),
    )


def submission_response(submission):
    return schemas.SubmissionResponse.model_validate(submission).model_copy(
        update={"status": review_service.visible_status(submission)}
    )


@router.post("/{ticket_id}/submissions", response_model=schemas.SubmissionResponse, status_code=status.HTTP_201_CREATED)
def submit_solution(
    ticket_id: UUID,
    submission: schemas.SubmissionCreate,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    ticket = get_owned_ticket(ticket_id, user_id, db)
    attempt = models.Submission(
        ticket=ticket,
        code_text=submission.code_text,
        openapi_spec=submission.openapi_spec,
        status="queued",
        pipeline_stage="queued",
    )

    # If client optionally supplied an OpenAPI spec, pre-score it immediately;
    # the cloud sandbox worker will overwrite with the real auto-extracted app.openapi().
    if isinstance(submission.openapi_spec, dict) and submission.openapi_spec:
        audit = api_auditor.audit_openapi_spec(submission.openapi_spec)
        attempt.reviews.append(
            models.Review(
                review_type="api_audit",
                score=audit["score"],
                categorized_result={"feedback": audit["details"]},
            )
        )
        grade = ticket_rubrics.grade_contract(ticket.title, ticket.hidden_criteria or {}, submission.openapi_spec)
        if grade is not None:
            score, result = grade
            attempt.reviews.append(
                models.Review(
                    review_type="ticket_requirements",
                    score=score,
                    categorized_result=result,
                )
            )

    ticket.status = "submitted"
    db.add(attempt)
    db.flush()
    submission_id = attempt.id
    db.commit()

    review_service.dispatch_review(db, submission_id)
    db.refresh(attempt)
    return submission_response(attempt)


@router.post("/submissions/{submission_id}/retry", response_model=schemas.SubmissionResponse)
def retry_submission_review(
    submission_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Re-dispatch a failed or delayed submission through the cloud review pipeline."""
    submission = db.scalar(
        select(models.Submission)
        .join(models.Ticket)
        .where(models.Submission.id == submission_id, models.Ticket.user_id == user_id)
    )
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    updated = review_service.retry_review(db, submission.id)
    return submission_response(updated)


@router.get("/submissions/{submission_id}", response_model=schemas.SubmissionDetail)
def get_submission(
    submission_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    submission = db.scalar(
        select(models.Submission)
        .join(models.Ticket)
        .where(models.Submission.id == submission_id, models.Ticket.user_id == user_id)
    )
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    attempts = db.scalars(
        select(models.Submission)
        .where(models.Submission.ticket_id == submission.ticket_id)
        .options(selectinload(models.Submission.reviews))
        .order_by(models.Submission.created_at, models.Submission.id)
    ).all()
    index = attempts.index(submission)
    previous = submission_response(attempts[index - 1]) if index else None
    return schemas.SubmissionDetail(
        **submission_response(submission).model_dump(),
        ticket_id=submission.ticket_id,
        ticket_title=submission.ticket.title,
        code_text=submission.code_text,
        openapi_spec=submission.openapi_spec,
        execution_output=submission.execution_output,
        previous_attempt=previous,
        attempts=[summarize_attempt(attempt) for attempt in attempts],
    )
