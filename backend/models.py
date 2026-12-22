from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

try:
    from backend.database import Base
except ImportError:
    from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    role = Column(String(20), default="recruiter", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    scans = relationship(
        "ResumeScan",
        back_populates="owner",
        cascade="all, delete-orphan",
    )


class ResumeScan(Base):
    __tablename__ = "resume_scans"
    __table_args__ = (
        Index("ix_resume_scans_user_id_id", "user_id", "id"),
        Index("ix_resume_scans_user_hash_ruleset", "user_id", "input_hash", "ruleset_version"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_name = Column(String(150))
    job_title = Column(String(150))
    resume_file_path = Column(Text, nullable=False)
    jd_text = Column(Text, nullable=False)
    match_score = Column(Integer, nullable=False)
    threshold_used = Column(Integer, default=70, nullable=False)
    ruleset_version = Column(String(64), nullable=True, index=True)
    input_hash = Column(String(64), nullable=True, index=True)
    matched_skills = Column(JSON, nullable=False)
    missing_skills = Column(JSON, nullable=False)
    experience_summary = Column(Text)
    status = Column(String(20), nullable=False)
    ai_feedback = Column(Text)
    interview_questions = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    owner = relationship("User", back_populates="scans")