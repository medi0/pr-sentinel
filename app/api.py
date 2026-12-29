import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Job, is_stale, now

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


def view(job: Job) -> dict:
    return {"id": job.id, "repo": job.repo, "pr": job.pr, "sha": job.sha,
            "status": job.status, "error": job.error, "updated_at": job.updated_at}


def routers(settings: Settings, engine: Engine, enqueue, ping) -> list[APIRouter]:
    bearer = HTTPBearer(auto_error=False)

    def authorize(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if not settings.api_token or not settings.api_token.get_secret_value():
            raise HTTPException(503, "API disabled: set API_TOKEN")
        expected = settings.api_token.get_secret_value().encode()
        if not creds or not hmac.compare_digest(creds.credentials.encode(), expected):
            raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})

    def find(db: Session, job_id: int, lock: bool = False) -> Job:
        job = db.get(Job, job_id, with_for_update=lock)
        if not job or job.repo not in settings.allowed_repos:
            raise HTTPException(404)
        return job

    public = APIRouter()
    private = APIRouter(prefix="/jobs", dependencies=[Depends(authorize)])

    @public.get("/ready")
    def ready():
        try:
            with Session(engine) as db:
                db.execute(text("select id from jobs limit 1"))
            ping()
        except Exception:  # noqa: BLE001 - any dependency failure means not ready
            raise HTTPException(503, "not ready") from None
        return {"status": "ready"}

    @private.get("")
    def history(limit: Limit = 20, offset: Offset = 0):
        allowed = Job.repo.in_(settings.allowed_repos)
        with Session(engine) as db:
            jobs = db.scalars(select(Job).where(allowed).order_by(Job.id.desc())
                              .limit(limit).offset(offset))
            return {"total": db.scalar(select(func.count(Job.id)).where(allowed)),
                    "items": [view(j) for j in jobs]}

    @private.get("/{job_id}")
    def status(job_id: int):
        with Session(engine) as db:
            return view(find(db, job_id))

    @private.get("/{job_id}/findings")
    def findings(job_id: int, limit: Limit = 50, offset: Offset = 0):
        with Session(engine) as db:
            items = find(db, job_id).findings or []
        return {"total": len(items), "items": items[offset:offset + limit]}

    @private.post("/{job_id}/retry", status_code=202)
    def retry(job_id: int):
        with Session(engine) as db:
            job = find(db, job_id, lock=True)
            if job.status != "failed" and not is_stale(job):
                raise HTTPException(409, "only failed or stale jobs can be retried")
            job.status, job.error, job.updated_at = "queued", None, now()
            db.commit()
            enqueue(job.id)
        return {"status": "accepted", "job_id": job_id}

    return [public, private]
