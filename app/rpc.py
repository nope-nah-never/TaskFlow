from pydantic import BaseModel
from typing import Optional, Any

class JsonRpcRequest(BaseModel):
    jsonrpc: str
    id: Optional[str | int] = None
    method: str
    params: Optional[dict] = None


class JsonRpcResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: Optional[str | int] = None
    result: Optional[Any] = None
    error: Optional[dict] = None

def ok(id, result) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": id,
        "result": result
    }

def err(id, code, message, data=None) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": id,
        "error": {
            "code": code,
            "message": message,
            "data": data
        }
    }