"""Sign in with Google on the website -- the same Google accounts as the Pi
(google_auth.py there), which knows them as "google:<sub>".

The page shows Google's own button (Google Identity Services) and posts the
ID token it gets here. Google checks it (tokeninfo), we check it was made for
our web client, and answer with our own signed session: "gs:<sub>.<expiry>.<sig>"
held by the page in memory and kept in an httpOnly cookie for reloads.
"""
import hashlib
import hmac
import time

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

import limits
import settings

router = APIRouter(prefix="/api/google")
COOKIE = "liza_google"
DAYS = 60


def _sign(text):
    if not settings.SESSION_SECRET:
        raise HTTPException(503, "Google sign-in is not set up on this server.")
    return hmac.new(settings.SESSION_SECRET.encode(), text.encode(), hashlib.sha256).hexdigest()


def make_session(sub, now=None):
    body = f"{sub}.{int((time.time() if now is None else now) + DAYS * 86400)}"
    return f"{body}.{_sign(body)}"


def account_of_session(token, now=None):
    """'google:<sub>' for a good, unexpired session; else None."""
    sub, _, rest = token.partition(".")
    expiry, _, sig = rest.partition(".")
    if not (sub and expiry.isdigit() and sig):
        return None
    if not hmac.compare_digest(sig, _sign(f"{sub}.{expiry}")) or int(expiry) < (time.time() if now is None else now):
        return None
    return f"google:{sub}"


def _with_cookie(payload, session):
    response = JSONResponse(payload)
    response.set_cookie(COOKIE, session, httponly=True, secure=True, samesite="lax",
                        max_age=DAYS * 86400, path="/api/google")
    return response


@router.get("/config")
def config():
    return {"clientId": settings.GOOGLE_WEB_CLIENT_ID}


@router.post("/signin")
async def signin(request: Request):
    limits.per_minute("google", limits.visitor_of(request), 10)
    credential = str((await request.json()).get("credential", ""))
    try:
        reply = httpx.get("https://oauth2.googleapis.com/tokeninfo",
                          params={"id_token": credential}, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(503, "Could not reach Google. Try again.")
    info = reply.json() if reply.status_code == 200 else {}
    if not info.get("sub") or info.get("aud") != settings.GOOGLE_WEB_CLIENT_ID:
        raise HTTPException(401, "Google sign-in did not work. Try again.")
    session = make_session(info["sub"])
    return _with_cookie({"sessionToken": session, "label": info.get("email"),
                         "name": info.get("name")}, session)


@router.post("/refresh")
def refresh(request: Request):
    session = request.cookies.get(COOKIE, "")
    if not account_of_session(session):
        raise HTTPException(401, "Please sign in.")
    return {"sessionToken": session}


@router.post("/signout")
def signout():
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, path="/api/google")
    return response
