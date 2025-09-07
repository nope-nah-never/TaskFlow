from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from .rpc import JsonRpcRequest, ok, err
from .tools.registry import list_capabilities, dispatch, TOOLS
from .db import SessionLocal, init_db
from .auth import verify_jwt 
from dotenv import load_dotenv
import os
from sqlalchemy import text
import json, time, hashlib
from fastapi import Header


load_dotenv()
app = FastAPI(title="TaskFlow MCP Server", version="1.0.0")

print("AUTH0_DOMAIN=", os.getenv("AUTH0_DOMAIN"))

IDEMP_CACHE = {}  # { key: (expires_at, response_dict) }
IDEMP_TTL = 60  # seconds
def _idem_key(tool: str, arguments: dict, raw_key: str | None):
    if not raw_key: return None
    h = hashlib.sha256()
    h.update(raw_key.encode())
    h.update(b"|")
    h.update(tool.encode())
    h.update(b"|")
    h.update(json.dumps(arguments, sort_keys=True).encode())
    return h.hexdigest()
def _idem_get(k: str | None):
    if not k: return None
    rec = IDEMP_CACHE.get(k)
    if not rec: return None
    exp, resp = rec
    if exp < time.time():
        IDEMP_CACHE.pop(k, None)
        return None
    return resp
def _idem_put(k: str | None, resp: dict):
    if not k: return
    IDEMP_CACHE[k] = (time.time() + IDEMP_TTL, resp)

@app.on_event("startup")
def _startup():
    init_db()

@app.get("/ready")
def ready():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db.execute(text("SELECT 1 FROM tasks LIMIT 1"))
        return {"status": "ready"}
    except Exception as e:
        return JSONResponse({"status": "not_ready", "detail":str(e)}, status_code=503)
    finally:
        db.close

@app.get("/health")
def health():
    return "OK"

@app.get("/mcp/capabilities")
def capabilities():
    return list_capabilities()

@app.post("/rpc")
async def rpc(request: Request, token= Depends(verify_jwt), idempotency_key: str | None = Header(default=None, convert_underscores=False)):

    # user_id = "dev_user"

    caller_id = token.get("sub") or "unknown_client"

    try: 
        payload = await request.json()
    except Exception as e:
        return JSONResponse(err(None, 400, 400, "Invalid JSON"), status_code=400)
    
    try:
        req = JsonRpcRequest(**payload)
    except Exception as e:
        return JSONResponse(err(payload.get("id"), 400, "Invalid JSON-RPC envelope", {"detail": str(e)}), status_code=400)
    
    if req.jsonrpc != "2.0":
        return JSONResponse(err(req.id, 400, "Invalid Request: jsonrpc must be '2.0'"), status_code=400)
    
    if req.method == "tools/list":
        return ok(req.id, list_capabilities())

    if req.method == "tools/call":
        params = req.params or {}
        tool = params.get("tool")
        arguments = params.get("arguments", {})

        entry = TOOLS.get(tool)
        if not entry:
            print(json.dumps({
                "event":"rpc_call","tool":tool,"outcome":"not_found",
                "request_id":req.id
            }))
            return JSONResponse(err(req.id, 404, "NotFound", {"detail": f"Unknown tool: {tool}"}), status_code=404)
        
        required = set(entry.get("required_scopes", []))
        token_scopes = set((token.get("scope") or "").split())
        if not required.issubset(token_scopes):
            print(json.dumps({
                "event":"rpc_call","tool":tool,"outcome":"forbidden",
                "missing_scopes": list(required - token_scopes),
                "request_id": req.id
            }))
            return JSONResponse(err(req.id, 403, "Forbidden", {"missing_scopes": list(required - token_scopes)}), status_code=403)

        t0 = time.time()
        sub = token.get("sub", "unknown")
        sub_hash = hashlib.sha256(sub.encode()).hexdigest()[:16]

        idem_key = _idem_key(tool, arguments, idempotency_key)
        cached = _idem_get(idem_key)
        if cached:
            return ok(req.id, cached)

        db = SessionLocal()
        try:
            data = dispatch(db, caller_id, tool, arguments)
            latency_ms = int((time.time()-t0)*1000)
            print(json.dumps({
                "event": "rpc_call", "tool": tool, "outcome": "ok",
                "latency_ms": latency_ms, "request_id": req.id, "sub_hash": sub_hash
            }))

            resp = {"ok": True, "data": data}
            _idem_put(idem_key, resp)
            return ok(req.id, resp)
        except LookupError as e:
            latency_ms = int((time.time() - t0) * 1000)
            print(json.dumps({
                "event":"rpc_call","tool":tool,"outcome":"not_found",
                "latency_ms":latency_ms,"request_id":req.id,"sub_hash":sub_hash,"detail":str(e)
            }))
            return JSONResponse(err(req.id, 404, "NotFound", {"detail": str(e)}), status_code=404)
        except ValueError as e:
            latency_ms = int((time.time() - t0) * 1000)
            print(json.dumps({
                "event":"rpc_call","tool":tool,"outcome":"validation_error",
                "latency_ms":latency_ms,"request_id":req.id,"sub_hash":sub_hash,"detail":str(e)
            }))
            return JSONResponse(err(req.id, 400, "ValidationError", {"detail": str(e)}), status_code=400)
        except Exception as e:
            latency_ms = int((time.time() - t0) * 1000)
            print(json.dumps({
                "event":"rpc_call","tool":tool,"outcome":"tool_error",
                "latency_ms":latency_ms,"request_id":req.id,"sub_hash":sub_hash,"detail":str(e)
            }))
            return JSONResponse(err(req.id, 400, "ToolError", {"detail": str(e)}), status_code=400)
        finally:
            db.close()
    
    return JSONResponse(err(req.id, -32601, f"Method not found: {req.method}"), status_code=404)