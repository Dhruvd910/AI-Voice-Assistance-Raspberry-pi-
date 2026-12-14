"""Phone sign-in through Tekurious AI's auth service (SMS one-time code).

The pages never see the app-client key: they call these routes and the
server forwards to api.tekurious.si with `x-api-key`. The refresh token lives
in an httpOnly cookie; the page only holds the short-lived session token, and
sends it to the rest of the API as `Authorization: Bearer tk:<token>`.
Adults only: the account holder is the parent; children are its profiles.
"""
import re

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

import limits
import settings

router = APIRouter(prefix="/api/phone")
COOKIE = "liza_tk_refresh"
E164 = re.compile(r"^\+[1-9]\d{7,14}$")


def tekurious(method, path, body=None, bearer=None):
    """Call the auth service; its error status and message are passed on."""
    if not settings.TEKURIOUS_API_KEY:
        raise HTTPException(503, "Phone sign-in is not set up on this server.")
    headers = {"x-api-key": settings.TEKURIOUS_API_KEY}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    try:
        reply = httpx.request(method, settings.TEKURIOUS_BASE + path, json=body,
                              headers=headers, timeout=15)
    except httpx.HTTPError as exc:
        print(f"[PHONE] {method} {path}: {type(exc).__name__} {exc}", flush=True)
        raise HTTPException(503, "Could not reach the sign-in service. Try again.")
    try:
        data = reply.json()
    except ValueError:
        data = {}
    if reply.status_code >= 400:
        message = data.get("message") or f"Sign-in failed ({reply.status_code})."
        raise HTTPException(reply.status_code, message if isinstance(message, str) else "; ".join(message))
    return data


def _with_cookie(payload, refresh_token):
    response = JSONResponse(payload)
    response.set_cookie(COOKIE, refresh_token, httponly=True, secure=True, samesite="lax",
                        max_age=60 * 60 * 24 * 60, path="/api/phone")
    return response


@router.get("/countries")
def countries():
    return tekurious("GET", "/v1/countries/allowed")


@router.post("/send")
async def send(request: Request):
    limits.per_minute("otp", limits.visitor_of(request), 3)
    body = await request.json()
    phone = str(body.get("phone", "")).strip()
    if not E164.match(phone):
        raise HTTPException(400, "Type the number with its country code, like +919812345678.")
    out = {"phone": phone}
    name = str(body.get("displayName", "")).strip()[:40]
    if name:  # a new account: the attestations the service requires
        if not body.get("agree"):
            raise HTTPException(400, "Tick the box to agree to the terms and privacy policy.")
        out.update(displayName=name, isAdult=True, acceptTerms=True, acceptPrivacy=True)
    return {"reqId": tekurious("POST", "/v1/otp/send", out)["reqId"]}


@router.post("/verify")
async def verify(request: Request):
    limits.per_minute("otp-verify", limits.visitor_of(request), 10)
    body = await request.json()
    data = tekurious("POST", "/v1/otp/verify",
                     {"reqId": str(body.get("reqId", "")), "otp": str(body.get("otp", "")).strip()})
    if data.get("pendingSignupId"):
        raise HTTPException(403, "This number is waiting for a guardian's approval.")
    return _with_cookie({"sessionToken": data["sessionToken"], "phone": data.get("phone"),
                         "isNew": data.get("isNew", False)}, data["refreshToken"])


@router.post("/refresh")
def refresh(request: Request):
    old = request.cookies.get(COOKIE)
    if not old:
        raise HTTPException(401, "Please sign in.")
    data = tekurious("POST", "/v1/session/refresh", {"refreshToken": old})
    me = tekurious("GET", "/v1/me", bearer=data["sessionToken"])
    return _with_cookie({"sessionToken": data["sessionToken"], "phone": me.get("phone"),
                         "name": me.get("displayName")}, data["refreshToken"])


@router.post("/signout")
def signout():
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, path="/api/phone")
    return response
