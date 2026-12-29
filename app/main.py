import hashlib
import hmac
import json
import logging

from fastapi import FastAPI, HTTPException, Request
from redis import Redis
from rq import Queue, Retry
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import routers
from app.config import Settings
from app.models import Job, is_stale, now

log = logging.getLogger(__name__)


def valid_signature(secret: str, body: bytes, header: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())


def create_app(settings: Settings | None = None, enqueue=None) -> FastAPI:
    settings = settings or Settings()
    engine = create_engine(settings.database_url)
    app = FastAPI(title="PR Sentinel")
    ping = lambda: None
    if enqueue is None:
        redis = Redis.from_url(settings.redis_url, socket_connect_timeout=3, socket_timeout=3)
        queue, ping = Queue(connection=redis), redis.ping

        def enqueue(job_id: int) -> None:
            queue.enqueue("app.worker.process", job_id, job_timeout=600,
                          retry=Retry(max=3, interval=[10, 60, 300]))

    def submit(job_id: int) -> None:
        try:
            enqueue(job_id)
        except Exception as exc:  # noqa: BLE001 - leave the job retryable
            with Session(engine) as db:
                job = db.get_one(Job, job_id)
                job.status, job.error = "failed", type(exc).__name__
                db.commit()
            raise HTTPException(503, "queue unavailable") from None

    for router in routers(settings, engine, submit, ping):
        app.include_router(router)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/webhook", status_code=202)
    async def webhook(request: Request):
        body = await request.body()
        if len(body) > 1_000_000:
            raise HTTPException(413)
        if not valid_signature(settings.webhook_secret.get_secret_value(), body,
                               request.headers.get("x-hub-signature-256", "")):
            raise HTTPException(401)
        if request.headers.get("x-github-event") != "pull_request":
            return {"status": "ignored"}
        try:
            data = json.loads(body)
            if data["action"] not in ("opened", "synchronize"):
                return {"status": "ignored"}
            repo = data["repository"]["full_name"]
            key = {"repo": repo, "pr": int(data["number"]),
                       "sha": data["pull_request"]["head"]["sha"]}
            installation = int(data["installation"]["id"])
        except (ValueError, KeyError, TypeError):
            raise HTTPException(400, "malformed payload") from None
        if repo not in settings.allowed_repos:
            raise HTTPException(403)
        with Session(engine) as db:
            job = Job(**key, installation=installation)
            db.add(job)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                job = db.scalars(select(Job).filter_by(**key).with_for_update()).one()
                if job.status != "failed" and not is_stale(job):
                    return {"status": "duplicate", "job_id": job.id}
                job.status, job.error, job.updated_at = "queued", None, now()
                job.installation = installation
                db.commit()
            submit(job.id)
            return {"status": "accepted", "job_id": job.id}

    return app
