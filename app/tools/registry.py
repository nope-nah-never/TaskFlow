from typing import Dict, Callable, Any, Type
from pydantic import BaseModel

from .schemas import (
    AddTaskIn, AddTaskOut,
    ListTasksIn, ListTasksOut,
    MarkDoneIn, OkResult
)

from . import handlers

def schema(model: type[BaseModel]) -> dict:
    # Pydantic v2 JSON Schema (draft-2020-12 style)
    return model.model_json_schema()

SERVER_ID = "taskflow.v1"
VERSION = "1.0.0"

TOOLS: Dict[str, dict] = {
    "add_task": {
        "name": "add_task",
        "description": "Create a task with description, optional due, optional priority.",
        "input_model": AddTaskIn,
        "output_model": AddTaskOut,
        "input_schema": schema(AddTaskIn),
        "output_schema": schema(AddTaskOut),
        "required_scopes": ["tasks:write"],
        "handler": handlers.add_task,
    },
    "list_tasks": {
        "name": "list_tasks",
        "description": "List tasks filtered by status/priority, newest first.",
        "input_model": ListTasksIn,
        "output_model": ListTasksOut,
        "input_schema": schema(ListTasksIn),
        "output_schema": schema(ListTasksOut),
        "required_scopes": ["tasks:read"],
        "handler": handlers.list_tasks,
    },
    "mark_task_done": {
        "name": "mark_task_done",
        "description": "Mark a task as completed by id.",
        "input_model": MarkDoneIn,
        "output_model": OkResult,
        "input_schema": schema(MarkDoneIn),
        "output_schema": schema(OkResult),
        "required_scopes": ["tasks:write"],
        "handler": handlers.mark_task_done,
    },
}

def list_capabilities() -> dict:
    return {
        "server_id": SERVER_ID,
        "version": VERSION,
        "auth": {
            "type": "oidc-jwt",
            "issuer": "https://dev-lyv151t2ctzf4qsr.us.auth0.com/",
            "audience": "https://taskflow.api",
        },
        "tools": [
            {
                "name": v["name"],
                "description": v["description"],
                "input_schema": v["input_schema"],
                "output_schema": v["output_schema"],
                "required_scopes": v["required_scopes"],
            }
            for v in TOOLS.values()
        ],
    }

def dispatch(db, user_id: str, tool: str, arguments: dict):
    if tool not in TOOLS:
        raise LookupError(f"Unknown tool: {tool}")
    
    entry = TOOLS[tool]
    InModel: Type[BaseModel] = entry["input_model"]
    OutModel: Type[BaseModel] = entry["output_model"]
    handler: Callable = entry["handler"]

    try:
        args_obj = InModel(**(arguments or {}))
    except Exception as e:
        raise ValueError(f"ValidationError: {e}")
    
    result = handler(db, user_id, args_obj)

    try:
        out = OutModel.model_validate(result) if not isinstance(result, OutModel) else result
    except Exception as e:
        raise RuntimeError(f"ToolOutputValidationError: {e}")

    return out.model_dump()
