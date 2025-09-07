from sqlalchemy import create_engine, Column, String, Text, DateTime, CheckConstraint
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import os, uuid

DATABASE_URL = os.getenv("SQLALCHEMY_DATABASE_URI", "sqlite:///./taskflow.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

def _task_id() -> str:
    return f"tsk_{uuid.uuid4().hex[:12]}"

class Task(Base):
    __tablename__ = "tasks"

    id = Column(String, primary_key=True, default=_task_id)
    user_id = Column(String, nullable=False)  # will come from JWT later
    description = Column(Text, nullable=False)
    due = Column(DateTime(timezone=True), nullable=True)
    priority = Column(String, nullable=True)  # low|medium|high|null
    status = Column(String, nullable=False, default="open")  # open|done
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('open','done')", name="ck_tasks_status"),
        CheckConstraint("(priority IN ('low','medium','high')) OR (priority IS NULL)", name="ck_tasks_priority"),
    )


def init_db():
    Base.metadata.create_all(engine)