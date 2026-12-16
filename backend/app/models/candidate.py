from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.match import Match


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Set when this candidate row is a self-service profile owned by a logged-in candidate user
    # (HR's bulk-upload rows leave this null, preserving the legacy matching pipeline's shape).
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, unique=True, index=True
    )
    # Set on rows created by an HR user's bulk CV upload. The legacy matching pipeline only ever
    # considers candidates uploaded by the HR user who owns the job, so one HR user's uploads (and
    # candidates' self-service profiles) are never visible to another.
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    resume_file: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    resume_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resume_content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Cached embedding of the candidate's profile text, used by the screening pipeline so it
    # doesn't call the embedding provider again on every screening run for an unchanged profile.
    profile_embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    profile_embedding_source_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    matches: Mapped[list["Match"]] = relationship(back_populates="candidate", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
