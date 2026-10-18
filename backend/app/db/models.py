"""
Database models for Resume Optimizer
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, Text, Float, String, CheckConstraint, 
    ForeignKey, UniqueConstraint, create_engine, event
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class SourceResume(Base):
    __tablename__ = "source_resume"

    id = Column(Integer, primary_key=True)
    version = Column(Integer, nullable=False)
    original_filename = Column(Text)
    latex = Column(Text, nullable=False)
    preamble = Column(Text, nullable=False)
    body = Column(Text, nullable=False)
    is_active = Column(Integer, nullable=False, default=0)
    created_at = Column(Text, nullable=False, default=lambda: datetime.now(timezone.utc).isoformat())

    sessions = relationship("Session", back_populates="source_resume")


class Prompt(Base):
    __tablename__ = "prompts"

    id = Column(Integer, primary_key=True)
    kind = Column(Text, nullable=False)
    version = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    is_active = Column(Integer, nullable=False, default=0)
    created_at = Column(Text, nullable=False, default=lambda: datetime.now(timezone.utc).isoformat())

    __table_args__ = (
        CheckConstraint("kind IN ('jd_analysis','tailor','repair')", name="ck_prompt_kind"),
        UniqueConstraint("kind", "version", name="uq_prompt_kind_version"),
    )


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    jd_text = Column(Text, nullable=False)
    source_resume_id = Column(Integer, ForeignKey("source_resume.id"), nullable=False)
    jd_analysis_json = Column(Text)
    judge_analysis_json = Column(Text)
    llm_output_latex = Column(Text)
    output_latex = Column(Text)
    pdf_path = Column(Text)
    ats_before = Column(Float)
    ats_after = Column(Float)
    compile_attempts = Column(Integer, default=0)
    status = Column(
        Text, nullable=False, default="running",
        # SQLite will enforce at INSERT time via check constraint
    )
    error_log = Column(Text)
    prompt_version_ids = Column(Text)
    created_at = Column(Text, nullable=False, default=lambda: datetime.now(timezone.utc).isoformat())
    updated_at = Column(Text, nullable=False, default=lambda: datetime.now(timezone.utc).isoformat())

    __table_args__ = (
        CheckConstraint("status IN ('running','ready','failed')", name="ck_session_status"),
    )

    source_resume = relationship("SourceResume", back_populates="sessions")
    change_summaries = relationship("ChangeSummary", back_populates="session", cascade="all, delete-orphan")
    guardrail_flags = relationship("GuardrailFlag", back_populates="session", cascade="all, delete-orphan")


class ChangeSummary(Base):
    __tablename__ = "change_summaries"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    section = Column(Text)
    before_text = Column(Text)
    after_text = Column(Text)
    reason = Column(Text)
    keyword = Column(Text)

    session = relationship("Session", back_populates="change_summaries")


class GuardrailFlag(Base):
    __tablename__ = "guardrail_flags"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    type = Column(Text, nullable=False)
    value = Column(Text)
    note = Column(Text)

    session = relationship("Session", back_populates="guardrail_flags")


class Setting(Base):
    __tablename__ = "settings"

    key = Column(Text, primary_key=True)
    value = Column(Text, nullable=False)
