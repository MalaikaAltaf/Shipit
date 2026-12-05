from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator
from datetime import datetime
from typing import Annotated
from uuid import UUID

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def check_password_size(cls, password: str) -> str:
        if len(password.encode("utf-8")) > 72:
            raise ValueError("Password must fit within 72 UTF-8 bytes")
        return password

class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TicketResponse(BaseModel):
    id: UUID
    title: str
    description: str
    difficulty: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class ClarificationCreate(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]

class ClarificationResponse(BaseModel):
    id: UUID
    role: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True

class SubmissionCreate(BaseModel):
    code_text: Annotated[str, StringConstraints(min_length=1, max_length=100_000)]
    openapi_spec: dict

class ReviewResponse(BaseModel):
    id: UUID
    review_type: str
    score: int
    categorized_result: dict
    created_at: datetime

    class Config:
        from_attributes = True

class SubmissionResponse(BaseModel):
    id: UUID
    status: str
    created_at: datetime
    reviews: list[ReviewResponse] = Field(default_factory=list)

    class Config:
        from_attributes = True


class AttemptSummary(BaseModel):
    id: UUID
    status: str
    created_at: datetime
    requirements_score: int | None
    api_score: int | None
    code_score: int | None


class SubmissionDetail(SubmissionResponse):
    ticket_id: UUID
    ticket_title: str
    code_text: str
    openapi_spec: dict
    attempts: list[AttemptSummary]
    previous_attempt: SubmissionResponse | None = None


class TicketHistory(TicketResponse):
    attempts: list[AttemptSummary]
