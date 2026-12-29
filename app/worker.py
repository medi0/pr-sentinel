import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import Settings
from app.github import GitHub
from app.models import Job, now
from app.pipeline import run_review

log = logging.getLogger(__name__)


def process(job_id: int, settings: Settings | None = None, client=GitHub) -> None:
    """Run one review. Raises on failure so the queue can retry it."""
    settings = settings or Settings()
    engine = create_engine(settings.database_url)
    try:
        with Session(engine) as db:
            job = db.get_one(Job, job_id)
            if job.status == "done":
                return
            job.status, job.error, job.updated_at = "running", None, now()
            db.commit()
            try:
                gh = client(settings.app_id, settings.private_key.get_secret_value(),
                            job.installation)
                result = run_review(gh, settings, job.repo, job.pr, job.sha)
            except Exception as exc:
                job.status, job.error, job.updated_at = "failed", type(exc).__name__, now()
                db.commit()
                log.error("job %s failed: %s", job_id, job.error)
                raise
            job.findings = [f.model_dump() for f in result]
            job.status, job.updated_at = "done", now()
            db.commit()
    finally:
        engine.dispose()
