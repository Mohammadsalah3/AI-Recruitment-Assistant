import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.candidate import Candidate
    from app.models.job import Job
    from app.models.user import User


class ScreeningRunStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScreeningAiStatus(str, enum.Enum):
    SUCCESS = "success"
    FAILED = "failed"


class ScreeningRun(Base):
    __tablename__ = "screening_runs"
    # The worker claims the oldest queued run; this index keeps that lookup cheap.
    __table_args__ = (Index("ix_screening_runs_status_created_at", "status", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    hr_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    top_k: Mapped[int] = mapped_column(Integer, nullable=False)
    applicant_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[ScreeningRunStatus] = mapped_column(
        Enum(ScreeningRunStatus, name="screening_run_status"), nullable=False, default=ScreeningRunStatus.QUEUED
    )
    # Worker bookkeeping: progress for the UI, a heartbeat so a crashed worker's run can be picked
    # up again, and an attempt counter so a run that keeps crashing eventually fails instead.
    progress_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Snapshot of the scoring weights used for this run (semantic/skill/experience), so historical
    # runs remain interpretable even if the weights are tuned later.
    scoring_weights: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped["Job"] = relationship()
    hr: Mapped["User | None"] = relationship()
    results: Mapped[list["ScreeningResult"]] = relationship(
        back_populates="screening_run", cascade="all, delete-orphan", order_by="ScreeningResult.rank"
    )


class ScreeningResult(Base):
    __tablename__ = "screening_results"
    __table_args__ = (UniqueConstraint("screening_run_id", "application_id", name="uq_screening_run_application"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    screening_run_id: Mapped[int] = mapped_column(
        ForeignKey("screening_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)

    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    skill_score: Mapped[float] = mapped_column(Float, nullable=False)
    experience_score: Mapped[float] = mapped_column(Float, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)

    skill_analysis: Mapped[dict] = mapped_column(JSON, nullable=False)
    experience_analysis: Mapped[dict] = mapped_column(JSON, nullable=False)

    ai_status: Mapped[ScreeningAiStatus] = mapped_column(
        Enum(ScreeningAiStatus, name="screening_ai_status"), nullable=False
    )
    ai_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    ai_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    interview_questions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    screening_run: Mapped["ScreeningRun"] = relationship(back_populates="results")
    application: Mapped["Application"] = relationship()
    candidate: Mapped["Candidate"] = relationship()
