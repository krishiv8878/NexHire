import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

default_db_path = BASE_DIR / "resume_ats.db"
DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip() or f"sqlite:///{default_db_path.as_posix()}"

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_interview_questions_column(db_engine=engine) -> None:
    """Safely add `interview_questions` to `resume_scans` on existing databases without losing data."""
    try:
        inspector = inspect(db_engine)
        if "resume_scans" not in inspector.get_table_names():
            return
        columns = {col["name"] for col in inspector.get_columns("resume_scans")}
        if "interview_questions" not in columns:
            with db_engine.begin() as conn:
                conn.execute(text("ALTER TABLE resume_scans ADD COLUMN interview_questions JSON"))
    except Exception:
        # Avoid blocking startup if table/column inspection runs before tables are ready
        pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()