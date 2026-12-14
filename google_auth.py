"""Sign in with Google on a device with no browser: Google's "TV" flow.

Liza shows a short code; the person opens google.com/device on their phone,
types it and picks their Google account. Meanwhile Liza asks Google every few
seconds whether that has happened. Needs an OAuth client of type "TVs and
Limited Input devices": GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET
in .env (for this client type Google does not treat the secret as secret).
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request

import config  # noqa: F401  (loads .env into os.environ)
from tekurious_auth import AuthError

DEVICE_URL = "https://oauth2.googleapis.com/device/code"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def _post(url, fields):
    data = urllib.parse.urlencode(fields).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15) as reply:
            return json.loads(reply.read())
    except urllib.error.HTTPError as err:
        try:
            return json.loads(err.read() or b"{}") | {"_status": err.code}
        except ValueError:
            raise AuthError(f"Google sign-in failed ({err.code}).", err.code)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AuthError("No internet. Check the Wi-Fi and try again.")


def _client():
    cid = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
    if not cid:
        raise AuthError("Google sign-in is not set up on this device yet.")
    return cid, os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")


def start():
    """{user_code, verification_url, device_code, interval, expires_in}."""
    cid, _ = _client()
    reply = _post(DEVICE_URL, {"client_id": cid, "scope": "openid email profile"})
    if "user_code" not in reply:
        raise AuthError(reply.get("error_description") or reply.get("error") or "Google sign-in failed.",
                        reply.get("_status", 0), reply.get("error"))
    return reply


def poll(device_code):
    """None while the person has not finished on their phone; then
    {sub, email, name}. Raises AuthError when refused or expired."""
    cid, secret = _client()
    reply = _post(TOKEN_URL, {"client_id": cid, "client_secret": secret, "device_code": device_code,
                              "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    error = reply.get("error")
    if error in ("authorization_pending", "slow_down"):
        return None
    if error == "access_denied":
        raise AuthError("Sign-in was cancelled on the phone.", 403, error)
    if error == "expired_token":
        raise AuthError("The code ran out of time. Start again.", 400, error)
    if error or "id_token" not in reply:
        raise AuthError(reply.get("error_description") or error or "Google sign-in failed.", 400, error)
    return claims(reply["id_token"])


def claims(id_token):
    """The id token's payload. It came straight from Google's token endpoint
    over HTTPS, so its signature need not be checked again here."""
    payload = id_token.split(".")[1]
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    return {"sub": data["sub"], "email": data.get("email"), "name": data.get("name") or data.get("given_name")}


if __name__ == "__main__":
    body = base64.urlsafe_b64encode(json.dumps({"sub": "42", "email": "a@b.c", "name": "Asha"}).encode()).decode().rstrip("=")
    assert claims(f"x.{body}.y") == {"sub": "42", "email": "a@b.c", "name": "Asha"}
    print("ok")
