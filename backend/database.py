import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

default_db_path = BASE_DIR / "resume_ats.db"
DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip() or f"sqlite:///{default_db_path.as_posix()}"

is_sqlite = DATABASE_URL.startswith("sqlite")
connect_args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_interview_questions_column(db_engine=engine) -> None:
    """Ensure `resume_scans` has all required columns and indexes on existing DBs."""
    inspector = inspect(db_engine)
    tables = set(inspector.get_table_names())
    if "resume_scans" not in tables:
        return

    existing_cols = {col["name"] for col in inspector.get_columns("resume_scans")}
    dialect = db_engine.dialect.name

    required_columns = {
        "interview_questions": "JSON" if dialect != "sqlite" else "TEXT",
        "ruleset_version": "VARCHAR(64)",
        "input_hash": "VARCHAR(64)",
        "threshold_used": "INTEGER DEFAULT 70",
    }

    with db_engine.begin() as conn:
        for col_name, col_type in required_columns.items():
            if col_name not in existing_cols:
                conn.execute(
                    text(f"ALTER TABLE resume_scans ADD COLUMN {col_name} {col_type}")
                )

        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_resume_scans_user_id "
                "ON resume_scans (user_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_resume_scans_ruleset_version "
                "ON resume_scans (ruleset_version)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_resume_scans_input_hash "
                "ON resume_scans (input_hash)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_resume_scans_user_id_id "
                "ON resume_scans (user_id, id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_resume_scans_user_hash_ruleset "
                "ON resume_scans (user_id, input_hash, ruleset_version)"
            )
        )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()