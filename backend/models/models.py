from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Repository(Base):
    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    url = Column(String, unique=True, index=True)
    local_path = Column(String)
    language_stats = Column(JSON, nullable=True) # e.g., {"Python": 80, "JS": 20}
    created_at = Column(DateTime, default=datetime.utcnow)
    last_scanned = Column(DateTime, nullable=True)

    tasks = relationship("DocumentationTask", back_populates="repository")

class DocumentationTask(Base):
    __tablename__ = "documentation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"))
    status = Column(String) # PENDING, RUNNING, COMPLETED, FAILED
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Coverage analytics
    files_scanned = Column(Integer, default=0)
    docs_generated = Column(Integer, default=0)
    coverage_percentage = Column(Integer, default=0)
    # MkDocs output folder under generated-docs/ (basename of clone/upload path at build time)
    site_slug = Column(String, nullable=True)

    repository = relationship("Repository", back_populates="tasks")
