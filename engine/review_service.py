import logging
import os
from datetime import datetime, timedelta, timezone

from qstash import QStash
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from engine import api_auditor, pm_engine, sandbox_runner, senior_reviewer, ticket_rubrics
from models import Clarification, Review, Submission, Ticket


logger = logging.getLogger(__name__)
WORKER_PATH = "/v1/internal/review-worker"
PENDING_STATUSES = {"pending", "evaluating", "pending_review", "queued"}
QUEUE_GRACE = timedelta(minutes=5)


def worker_url():
    base_url = os.getenv("APP_BASE_URL", "").strip().rstrip("/")
    return f"{base_url}{WORKER_PATH}" if base_url else None


def visible_status(submission):
    status = submission.status
    if status in PENDING_STATUSES:
        created_at = submission.created_at
        if created_at is not None and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if created_at is not None and datetime.now(timezone.utc) - created_at >= QUEUE_GRACE:
            return "review_delayed"
        return "queued"
    return status


def _upsert_review(submission: Submission, review_type: str, score: int, categorized_result: dict):
    existing = next((r for r in submission.reviews if r.review_type == review_type), None)
    if existing is not None:
        existing.score = score
        existing.categorized_result = categorized_result
    else:
        submission.reviews.append(
            Review(
                submission_id=submission.id,
                review_type=review_type,
                score=score,
                categorized_result=categorized_result,
            )
        )


def process_review(db, submission_id):
    """Execute the full cloud-only review pipeline under a row lock."""
    submission = db.scalar(
        select(Submission)
        .where(Submission.id == submission_id)
        .options(
            selectinload(Submission.reviews),
            selectinload(Submission.ticket).selectinload(Ticket.scenario),
        )
        .with_for_update()
    )
    if submission is None:
        db.rollback()
        return "missing"

    if submission.status == "reviewed" and any(r.review_type == "code_review" for r in submission.reviews):
        db.commit()
        return "reviewed"

    ticket = submission.ticket
    scenario = ticket.scenario
    hidden_tests = scenario.hidden_tests if scenario else ""
    hidden_constraints = (scenario.hidden_constraints if scenario else []) or []

    submission.pipeline_stage = "sandbox_running"
    db.commit()

    # 1. Run Modal Cloud Sandbox (auto-extract OpenAPI + hidden pytest + static analysis)
    try:
        sandbox_result = sandbox_runner.run_in_modal_sandbox(
            code_text=submission.code_text,
            tests_text=hidden_tests,
            run_static=True,
        )
    except sandbox_runner.SandboxError:
        logger.exception("Modal cloud sandbox failed for submission %s", submission.id)
        submission.status = "review_failed"
        submission.pipeline_stage = "review_failed"
        db.commit()
        return "review_failed"

    submission.pipeline_stage = "analyzing"
    submission.execution_output = {
        "import_ok": sandbox_result.get("import_ok", False),
        "import_error": sandbox_result.get("import_error"),
        "tests_passed": sandbox_result.get("tests_passed", 0),
        "tests_total": sandbox_result.get("tests_total", 0),
        "tests": sandbox_result.get("tests", []),
    }

    extracted_spec = sandbox_result.get("openapi_spec")
    if isinstance(extracted_spec, dict) and extracted_spec:
        submission.openapi_spec = extracted_spec
    effective_spec = submission.openapi_spec if isinstance(submission.openapi_spec, dict) else {}

    # 2. Behavioral Tests Review
    tests = sandbox_result.get("tests", [])
    tests_total = sandbox_result.get("tests_total", 0)
    tests_passed = sandbox_result.get("tests_passed", 0)
    if not sandbox_result.get("import_ok"):
        behavioral_score = 0
    elif tests_total > 0:
        behavioral_score = round(100 * tests_passed / tests_total)
    else:
        behavioral_score = 100

    _upsert_review(
        submission,
        "behavioral_tests",
        behavioral_score,
        {
            "import_ok": sandbox_result.get("import_ok", False),
            "import_error": sandbox_result.get("import_error"),
            "passed": tests_passed,
            "total": tests_total,
            "tests": tests,
        },
    )

    # 3. API Design Audit & Contract Rubric (on auto-extracted OpenAPI spec)
    audit = api_auditor.audit_openapi_spec(effective_spec)
    _upsert_review(submission, "api_audit", audit["score"], {"feedback": audit["details"]})

    grade = ticket_rubrics.grade_contract(ticket.title, ticket.hidden_criteria or {}, effective_spec)
    if grade is not None:
        rubric_score, rubric_result = grade
        _upsert_review(submission, "ticket_requirements", rubric_score, rubric_result)

    # 4. Ambiguity Discovery Review
    question_count = (
        db.query(Clarification)
        .filter(Clarification.ticket_id == ticket.id, Clarification.role == "student")
        .count()
    )
    discovery_score, discovery_result = pm_engine.grade_ambiguity_discovery(
        hidden_constraints=hidden_constraints,
        discovered_ids=ticket.discovered_constraints or [],
        question_count=question_count,
    )
    _upsert_review(submission, "ambiguity_discovery", discovery_score, discovery_result)

    # 5. Static Analysis + AI Senior Engineer Code Review
    submission.pipeline_stage = "ai_reviewing"
    db.commit()

    static_data = sandbox_result.get("static_analysis") or {"score": 100, "details": []}
    senior_feedback = senior_reviewer.generate_senior_review(
        scenario_title=ticket.title,
        starter_code=scenario.starter_code if scenario else "",
        submitted_code=submission.code_text,
        hidden_constraints=hidden_constraints,
        test_results=tests,
        static_findings=static_data.get("details", []),
    )

    _upsert_review(
        submission,
        "code_review",
        static_data.get("score", 100),
        {
            "feedback": static_data.get("details", []),
            "senior_review": senior_feedback,
        },
    )

    submission.status = "reviewed"
    submission.pipeline_stage = "reviewed"
    db.commit()
    return "reviewed"


def dispatch_review(db, submission_id):
    token = os.getenv("QSTASH_TOKEN", "").strip()
    url = worker_url()
    if not token or not url:
        process_review(db, submission_id)
        return
    try:
        QStash(token=token).message.publish_json(
            url=url, body={"submission_id": str(submission_id)},
        )
    except Exception:
        logger.warning("Could not dispatch review via QStash for submission %s", submission_id)
        submission = db.scalar(
            select(Submission).where(Submission.id == submission_id).with_for_update()
        )
        if submission and submission.status == "queued":
            submission.status = "review_failed"
            submission.pipeline_stage = "review_failed"
        db.commit()


def retry_review(db, submission_id):
    """Reset a failed/delayed submission to queued and re-dispatch it."""
    submission = db.scalar(
        select(Submission).where(Submission.id == submission_id).with_for_update()
    )
    if submission is None:
        db.rollback()
        return None
    submission.status = "queued"
    submission.pipeline_stage = "queued"
    db.commit()
    dispatch_review(db, submission_id)
    db.refresh(submission)
    return submission
