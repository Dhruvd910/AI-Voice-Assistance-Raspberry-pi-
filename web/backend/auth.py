"""Who is asking: the signed-in account behind a request.

The same accounts as Liza on the Pi, named the same way there
(device_login.py): "phone:<Tekurious userId>" or "google:<Google sub>".
The page sends `Authorization: Bearer tk:<Tekurious session>` (phone_auth.py)
or `Bearer gs:<our signed Google session>` (google_signin.py).
"""
import threading
import time

from fastapi import HTTPException, Request

import google_signin
import phone_auth

CACHE_S = 300                 # a phone session is re-checked with Tekurious every five minutes
_cache, _lock = {}, threading.Lock()


def account_of(request: Request):
    """The signed-in account, or a 401 the page answers with the sign-in screen."""
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if token.startswith("gs:"):
        account = google_signin.account_of_session(token[3:])
        if not account:
            raise HTTPException(401, "Please sign in again.")
        return account
    if not token.startswith("tk:"):
        raise HTTPException(401, "Please sign in.")
    now = time.time()
    with _lock:
        hit = _cache.get(token)
    if hit and hit[1] > now:
        return hit[0]
    try:
        me = phone_auth.tekurious("GET", "/v1/me", bearer=token[3:])
    except HTTPException as err:
        raise HTTPException(401 if err.status_code in (401, 403) else err.status_code, err.detail)
    account = "phone:" + str(me.get("userId") or me.get("id"))
    with _lock:
        if len(_cache) > 5000:
            _cache.clear()
        _cache[token] = (account, now + CACHE_S)
    return account
