"""SQLAlchemy models and database helpers."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from ..core.config import data_dir, database_url

Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True)
    session_id = Column(String(64), index=True, nullable=False)
    name = Column(String(200), nullable=False)
    source_type = Column(String(20), nullable=False)  # sample | github | zip
    source_url = Column(String(500), nullable=True)
    revision = Column(String(100), nullable=True)
    status = Column(String(20), default="pending", nullable=False)
    error = Column(Text, nullable=True)
    settings = Column(JSON, default=dict)
    stats = Column(JSON, default=dict)
    analysis = Column(JSON, nullable=True)
    health = Column(JSON, nullable=True)
    changes = Column(JSON, nullable=True)
    diagrams = Column(JSON, nullable=True)
    manifest = Column(JSON, nullable=True)
    build = Column(JSON, nullable=True)
    ai_notes = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    jobs = relationship("Job", back_populates="project", cascade="all, delete-orphan")

    def to_summary(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "source_type": self.source_type,
            "source_url": self.source_url,
            "revision": self.revision,
            "status": self.status,
            "error": self.error,
            "stats": self.stats or {},
            "health": {
                "score": (self.health or {}).get("score"),
                "grade": (self.health or {}).get("grade"),
                "coverage": (self.health or {}).get("coverage"),
            },
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    kind = Column(String(20), nullable=False)  # process | regenerate
    status = Column(String(20), default="pending", nullable=False)  # pending running completed failed
    progress = Column(Integer, default=0)
    step = Column(String(200), default="Queued")
    error = Column(Text, nullable=True)
    result = Column(JSON, nullable=True)
    payload = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="jobs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "kind": self.kind,
            "status": self.status,
            "progress": self.progress,
            "step": self.step,
            "error": self.error,
            "result": self.result,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }


engine = create_engine(database_url(), connect_args={"check_same_thread": False}, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    data_dir()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
