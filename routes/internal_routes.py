import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ValidationError
from qstash import Receiver
from qstash.errors import SignatureError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from uuid import UUID

from database import get_db
from engine.review_service import process_review, worker_url


router = APIRouter(prefix="/v1/internal", tags=["internal"])


class ReviewJob(BaseModel):
    submission_id: UUID


@router.post("/review-worker")
async def review_worker(
    request: Request,
    upstash_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    keys = [os.getenv(name, "").strip() for name in (
        "QSTASH_CURRENT_SIGNING_KEY", "QSTASH_NEXT_SIGNING_KEY",
    )]
    url = worker_url()
    if not upstash_signature or not all(keys) or not url:
        raise HTTPException(status_code=401, detail="QStash verification required")

    try:
        raw_body = (await request.body()).decode("utf-8")
        Receiver(*keys).verify(signature=upstash_signature, body=raw_body, url=url)
    except (SignatureError, UnicodeError, KeyError, AttributeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid QStash signature") from exc
    try:
        job = ReviewJob.model_validate_json(raw_body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Invalid review job") from exc

    result = await run_in_threadpool(process_review, db, job.submission_id)
    if result == "missing":
        raise HTTPException(status_code=404, detail="Submission not found")
    if result == "review_failed":
        raise HTTPException(status_code=503, detail="Static analysis could not complete")
    return {"status": result}
