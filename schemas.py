from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator
from datetime import datetime
from typing import Annotated, Any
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


class ScenarioSummary(BaseModel):
    id: UUID
    slug: str
    source: str
    track: str
    difficulty: str
    title: str
    public_description: str

    class Config:
        from_attributes = True


class ScenarioGenerateRequest(BaseModel):
    domain: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)] = "ecommerce"
    track: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=30)] = "api_design"
    difficulty: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20)] = "junior"


class VerificationSummary(BaseModel):
    reference_tests_passed: int
    reference_tests_total: int
    starter_tests_failed: int
    attempts_used: int


class ScenarioGenerateResponse(BaseModel):
    ticket: "TicketResponse"
    verification: VerificationSummary


class TicketResponse(BaseModel):
    id: UUID
    scenario_id: UUID | None = None
    title: str
    description: str
    difficulty: str
    track: str = "api_design"
    status: str
    starter_code: str | None = None
    clarification_hints: list[str] = Field(default_factory=list)
    discovered_count: int = 0
    total_constraints: int = 0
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
    discovered_count: int | None = None
    total_constraints: int | None = None
    newly_discovered: list[str] = Field(default_factory=list)
    pm_uncertain: bool = False

    class Config:
        from_attributes = True


class DryRunCreate(BaseModel):
    code_text: Annotated[str, StringConstraints(min_length=1, max_length=100_000)]


class DryRunTestItem(BaseModel):
    name: str
    passed: bool
    duration_ms: float = 0.0
    error: str | None = None


class DryRunResponse(BaseModel):
    import_ok: bool
    import_error: str | None = None
    tests_passed: int
    tests_total: int
    tests: list[DryRunTestItem] = Field(default_factory=list)


class SubmissionCreate(BaseModel):
    code_text: Annotated[str, StringConstraints(min_length=1, max_length=100_000)]
    openapi_spec: dict[str, Any] | None = None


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
    pipeline_stage: str = "queued"
    created_at: datetime
    reviews: list[ReviewResponse] = Field(default_factory=list)

    class Config:
        from_attributes = True


class AttemptSummary(BaseModel):
    id: UUID
    status: str
    created_at: datetime
    behavioral_score: int | None = None
    requirements_score: int | None = None
    api_score: int | None = None
    code_score: int | None = None
    discovery_score: int | None = None


class SubmissionDetail(SubmissionResponse):
    ticket_id: UUID
    ticket_title: str
    code_text: str
    openapi_spec: dict | None = None
    execution_output: dict | None = None
    attempts: list[AttemptSummary]
    previous_attempt: SubmissionResponse | None = None


class TicketHistory(TicketResponse):
    attempts: list[AttemptSummary]
