from sqlalchemy.orm import Session
from datetime import datetime, timezone
import base64, json
from sqlalchemy import and_

from ..db import Task
from .schemas import (
    AddTaskIn, AddTaskOut,
    ListTasksIn, ListTasksOut, TaskItem,
    MarkDoneIn, OkResult
)

def add_task(db: Session, user_id: str, args: AddTaskIn) -> AddTaskOut:
    row = Task(user_id = user_id,
               description = args.description.strip(),
               due = args.due,
               priority = args.priority,
               status = "open",
               created_at = datetime.now(timezone.utc),
               updated_at = datetime.now(timezone.utc),
               )
    
    db.add(row)
    db.commit()
    db.refresh(row)

    return AddTaskOut(id = row.id,
                      description=row.description,
                      due = row.due,
                      priority = row.priority,
                      status=row.status,
                      created_at=row.created_at
                    )

def list_tasks(db: Session, user_id: str, args: ListTasksIn) -> ListTasksOut:
    q = db.query(Task).filter(Task.user_id == user_id)

    if args.status != "all":
        q = q.filter(Task.status == args.status)
    if args.priority:
        q = q.filter(Task.priority == args.priority)

    if args.cursor:
        created_at_iso, last_id = _decode_cursor(args.cursor)

        q = q.filter(
            (Task.created_at < created_at_iso) | and_(Task.created_at == created_at_iso, Task.id < last_id)
        )

    
    q = q.order_by(Task.created_at.desc(), Task.id.desc()).limit(args.limit)
    rows = q.all()

    has_more = len(rows) > args.limit
    rows = rows[:args.limit]

    items = [
        TaskItem(
            id = r.id,
            description= r.description,
            due = r.due,
            status = r.status,
            created_at = r.created_at,
        )
        for r in rows
    ]

    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = _encode_cursor(last.created_at, last.id)

    return ListTasksOut(items = items, next_cursor = next_cursor)

def mark_task_done(db: Session, user_id: str, args: MarkDoneIn) -> OkResult:
    row = db.query(Task).filter(Task.id == args.id, Task.user_id == user_id).one_or_none()

    if not row:
        raise ValueError("NotFound: task does not exist or is not owned by user")
    
    row.status = "done"
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return OkResult(ok = True)

def _encode_cursor(created_at, id):
    payload = {"created_at": created_at.isoformat(), "id":id}
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()

def _decode_cursor(cursor: str):
    try:
        obj = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return obj["created_at"], obj["id"]
    except Exception:
        raise ValueError("Invalid cursor")