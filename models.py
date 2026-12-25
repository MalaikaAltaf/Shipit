import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Integer, Text, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, unique=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    tickets = relationship("Ticket", back_populates="user")


class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug = Column(Text, unique=True, nullable=False)
    source = Column(Text, nullable=False, default="curated")  # 'curated' | 'generated'
    track = Column(Text, nullable=False, default="api_design")  # api_design, bugfix_async, database, security, refactor
    difficulty = Column(Text, nullable=False, default="junior")
    title = Column(Text, nullable=False)
    public_description = Column(Text, nullable=False)
    starter_code = Column(Text, nullable=False)
    public_tests = Column(Text, nullable=False)
    hidden_tests = Column(Text, nullable=False)
    hidden_constraints = Column(JSON, nullable=False, default=list)
    non_goals = Column(JSON, nullable=False, default=list)
    clarification_hints = Column(JSON, nullable=False, default=list)
    rubric_config = Column(JSON, nullable=False, default=dict)
    verified = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    tickets = relationship("Ticket", back_populates="scenario")


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    scenario_id = Column(UUID(as_uuid=True), ForeignKey("scenarios.id"), nullable=True)
    title = Column(Text, nullable=False)
    description = Column(Text, nullable=False)
    hidden_criteria = Column(JSON, nullable=False, default=dict)
    discovered_constraints = Column(JSON, nullable=False, default=list)
    difficulty = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="open")
    created_at = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User", back_populates="tickets")
    scenario = relationship("Scenario", back_populates="tickets")
    clarifications = relationship("Clarification", back_populates="ticket")
    submissions = relationship("Submission", back_populates="ticket")


class Clarification(Base):
    __tablename__ = "clarifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"))
    role = Column(Text, nullable=False)  # 'student' or 'pm_engine'
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    ticket = relationship("Ticket", back_populates="clarifications")


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"))
    code_text = Column(Text, nullable=False)
    openapi_spec = Column(JSON, nullable=True)
    status = Column(Text, nullable=False, default="queued")
    pipeline_stage = Column(Text, nullable=False, default="queued")
    execution_output = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    ticket = relationship("Ticket", back_populates="submissions")
    reviews = relationship("Review", back_populates="submission")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    submission_id = Column(UUID(as_uuid=True), ForeignKey("submissions.id"))
    review_type = Column(Text, nullable=False)  # 'behavioral_tests' | 'api_audit' | 'code_review' | 'ambiguity_discovery' | 'ticket_requirements'
    score = Column(Integer, nullable=False)
    categorized_result = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    submission = relationship("Submission", back_populates="reviews")
