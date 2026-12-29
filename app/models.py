from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, DateTime, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Finding(BaseModel):
    path: str
    line: int = Field(gt=0)
    rule: str = "ai"
    severity: Literal["critical", "high", "medium", "low", "informational"]
    title: str
    explanation: str
    suggestion: str = ""
    evidence: str = ""
    confidence: Literal["high", "medium", "low"] = "medium"
    source: Literal["ruff", "bandit", "ai"] = "ai"


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("repo", "pr", "sha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    repo: Mapped[str]
    pr: Mapped[int]
    sha: Mapped[str]
    installation: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(default="queued")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    error: Mapped[str | None]
    findings: Mapped[list | None] = mapped_column(JSON)


def is_stale(job: Job) -> bool:
    seen = job.updated_at
    if seen.tzinfo is None:  # SQLite drops the timezone
        seen = seen.replace(tzinfo=UTC)
    return job.status != "done" and now() - seen > timedelta(minutes=30)
