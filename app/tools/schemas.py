from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "done", "all"]

class AddTaskIn(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    due: Optional[datetime] = None
    priority: Optional[Priority] = None


class AddTaskOut(BaseModel):
    id: str
    description: str
    due: Optional[datetime] = None
    priority: Optional[Priority] = None
    status: Literal["open", "done"]
    created_at: datetime


class TaskItem(BaseModel):
    id: str
    description: str
    due: Optional[datetime] = None
    priority: Optional[Priority] = None
    status: Literal["open", "done"]
    created_at: datetime


class ListTasksIn(BaseModel):
    status: Status = "open"
    priority: Optional[Priority] = None
    limit: int = 50
    cursor: Optional[str] = None


class ListTasksOut(BaseModel):
    items: list[TaskItem]
    next_cursor: Optional[str] = None


class MarkDoneIn(BaseModel):
    id: str


class OkResult(BaseModel):
    ok: bool = True