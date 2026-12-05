import logging
import os
from datetime import datetime, timedelta, timezone

from qstash import QStash
from sqlalchemy import select

from engine import code_review
from models import Review, Submission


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


def process_review(db, submission_id):
    # Lock the submission until the review is committed so concurrent deliveries
    # cannot create multiple reviews for the same submission.
    submission = db.scalar(
        select(Submission).where(Submission.id == submission_id).with_for_update()
    )
    if submission is None:
        db.rollback()
        return "missing"
    if any(review.review_type == "code_review" for review in submission.reviews):
        submission.status = "reviewed"
        db.commit()
        return "reviewed"
    try:
        results = code_review.run_static_analysis(submission.code_text)
    except code_review.AnalysisError:
        logger.exception("Static analysis failed for submission %s", submission.id)
        submission.status = "review_failed"
        db.commit()
        return "review_failed"
    db.add(Review(
        submission_id=submission.id, review_type="code_review", score=results["score"],
        categorized_result={"feedback": results["details"]},
    ))
    submission.status = "reviewed"
    db.commit()
    return "reviewed"


def dispatch_review(db, submission_id):
    token = os.getenv("QSTASH_TOKEN", "").strip()
    if not token:
        process_review(db, submission_id)
        return
    try:
        url = worker_url()
        if not url:
            raise ValueError("APP_BASE_URL is required when QSTASH_TOKEN is configured")
        QStash(token=token).message.publish_json(
            url=url, body={"submission_id": str(submission_id)},
        )
    except Exception:
        logger.warning("Could not dispatch code review for submission %s", submission_id)
        submission = db.scalar(
            select(Submission).where(Submission.id == submission_id).with_for_update()
        )
        if submission.status == "queued":
            submission.status = "review_failed"
        db.commit()
