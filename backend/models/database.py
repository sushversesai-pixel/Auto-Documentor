from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, text, inspect

import os

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./auto_doc.db")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def ensure_schema() -> None:
    """Apply lightweight SQLite migrations when columns are added."""
    if not str(engine.url).startswith("sqlite"):
        return
    try:
        inspector = inspect(engine)
        if not inspector.has_table("documentation_tasks"):
            return
        cols = {c["name"] for c in inspector.get_columns("documentation_tasks")}
        if "site_slug" not in cols:
            with engine.connect() as conn:
                conn.execute(
                    text("ALTER TABLE documentation_tasks ADD COLUMN site_slug VARCHAR")
                )
                conn.commit()
    except Exception:
        pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
