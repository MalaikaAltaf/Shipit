from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List

from database import get_db
from auth import get_current_user_id
import models
import schemas
from engine import pm_engine

def get_owned_ticket(ticket_id: UUID, user_id: UUID, db: Session):
    ticket = db.query(models.Ticket).filter_by(id=ticket_id, user_id=user_id).first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket

router = APIRouter(prefix="/v1/tickets", tags=["tickets"])

@router.post("", response_model=schemas.TicketResponse, status_code=status.HTTP_201_CREATED)
def request_new_ticket(
    scenario: str | None = None,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Generate a new ticket for the student."""
    try:
        ticket_data = pm_engine.generate_new_ticket(scenario)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    
    db_ticket = models.Ticket(
        user_id=user_id,
        title=ticket_data["title"],
        description=ticket_data["description"],
        hidden_criteria=ticket_data["hidden_criteria"],
        difficulty=ticket_data["difficulty"],
        status="open"
    )
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)
    return db_ticket

@router.get("/{ticket_id}", response_model=schemas.TicketResponse)
def get_ticket(ticket_id: UUID, user_id: UUID = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Get details of a specific ticket."""
    return get_owned_ticket(ticket_id, user_id, db)

@router.post("/{ticket_id}/clarifications", response_model=schemas.ClarificationResponse, status_code=status.HTTP_201_CREATED)
def ask_clarification(ticket_id: UUID, clarification: schemas.ClarificationCreate, user_id: UUID = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Ask the PM engine a clarifying question about a ticket."""
    ticket = get_owned_ticket(ticket_id, user_id, db)

    # Record the student's question
    student_msg = models.Clarification(ticket_id=ticket_id, role="student", message=clarification.message)
    db.add(student_msg)
    
    # Get the PM engine's answer
    pm_answer = pm_engine.answer_clarifying_question(ticket.title, clarification.message)
    
    # Record the PM engine's answer
    pm_msg = models.Clarification(ticket_id=ticket_id, role="pm_engine", message=pm_answer)
    db.add(pm_msg)
    
    db.commit()
    db.refresh(pm_msg)
    
    # Return the PM engine's response
    return pm_msg

@router.get("/{ticket_id}/clarifications", response_model=List[schemas.ClarificationResponse])
def get_clarifications(ticket_id: UUID, user_id: UUID = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Get the full thread of questions and answers for a ticket."""
    get_owned_ticket(ticket_id, user_id, db)
        
    clarifications = db.query(models.Clarification).filter(models.Clarification.ticket_id == ticket_id).order_by(models.Clarification.created_at).all()
    return clarifications
