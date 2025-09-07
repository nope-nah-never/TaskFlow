import time, os
from functools import lru_cache
from typing import Optional
from fastapi import Depends, HTTPException, Header
from jose import jwt
import requests
from dotenv import load_dotenv

load_dotenv()

AUTH0_DOMAIN = os.getenv("AUTH0_DOMAIN")
AUTH0_AUDIENCE = os.getenv("AUTH0_AUDIENCE")
ISSUER = os.getenv("AUTH0_ISSUER")
JWKS_URL = f"https://{AUTH0_DOMAIN}/.well-known/jwks.json"
JWKS_CACHE_SECONDS = int(os.getenv("AUTH0_JWKS_CACHE_SECONDS", "3600"))

_cache = {"jwks": None, "fetched_at": 0}

def _get_jwks():
    now = time.time()
    if not _cache["jwks"] or now - _cache["fetched_at"] > JWKS_CACHE_SECONDS:
        resp = requests.get(JWKS_URL, timeout=5)
        resp.raise_for_status()
        _cache["jwks"] = resp.json()
        _cache["fetched_at"] = now
    return _cache["jwks"]

def _get_signing_key(kid: str):
    jwks = _get_jwks()
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    raise HTTPException(status_code=401, detail="Invalid token kid")

def verify_jwt(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split()[1]
    headers = jwt.get_unverified_header(token)
    key = _get_signing_key(headers["kid"])

    try:
        payload = jwt.decode(
            token,
            key,
            audience=AUTH0_AUDIENCE,
            issuer=ISSUER,
            algorithms=[key.get("alg", "RS256")]
        )
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")
    return payload  # contains 'sub' and may contain 'scope'

def require_scopes(*needed_scopes: str):
    def dep(payload = Depends(verify_jwt)):
        print(payload)
        scopes = set((payload.get("scope") or "").split())
        missing = [s for s in needed_scopes if s not in scopes]
        if missing:
            raise HTTPException(status_code=403, detail=f"Missing scopes: {missing}")
        return payload
    return dep