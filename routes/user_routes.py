from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, defer, selectinload

from auth import get_current_user_id
from database import get_db
import models
import schemas
from routes.submission_routes import summarize_attempt
from routes.ticket_routes import serialize_ticket

router = APIRouter(prefix="/v1/users", tags=["users"])


@router.get("/me/history", response_model=List[schemas.TicketHistory])
def get_history(user_id: UUID = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Fetch all past tickets and their scores for the current user."""
    tickets = (
        db.query(models.Ticket)
        .filter(models.Ticket.user_id == user_id)
        .options(
            selectinload(models.Ticket.scenario),
            selectinload(models.Ticket.submissions).options(
                defer(models.Submission.code_text),
                defer(models.Submission.openapi_spec),
                selectinload(models.Submission.reviews).defer(models.Review.categorized_result),
            ),
        )
        .order_by(models.Ticket.created_at.desc())
        .all()
    )
    return [
        schemas.TicketHistory(
            **serialize_ticket(ticket).model_dump(),
            attempts=[
                summarize_attempt(attempt)
                for attempt in sorted(ticket.submissions, key=lambda attempt: (attempt.created_at, attempt.id))
            ],
        )
        for ticket in tickets
    ]
