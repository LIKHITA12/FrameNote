from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class JobClip(Base):
    __tablename__ = "job_clips"
    # Mirrors migration 20261205_0025, so tests built from the models enforce the same rule as the database.
    # end == start is a single-moment bookmark.
    __table_args__ = (CheckConstraint("end_seconds >= start_seconds", name="ck_job_clips_valid_range"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    start_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    end_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    # Free-text notes on the clip; writing them is a Solo Pro feature.
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    job = relationship("Job", back_populates="clips")
