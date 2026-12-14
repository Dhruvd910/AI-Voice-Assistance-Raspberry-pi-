"""Parent sign-in on the device: Tekurious AI phone + SMS code.

The same service and flow as the website (web/backend/phone_auth.py). The
app-client key comes from .env (TEKURIOUS_API_KEY). What is kept after
sign-in, and where, is device_login.py's business.
"""
import json
import os
import urllib.error
import urllib.request

import config  # noqa: F401  (loads .env into os.environ)

BASE = os.getenv("TEKURIOUS_BASE", "https://api.tekurious.si")


class AuthError(Exception):
    """The service said no. `status` is its HTTP status (0 = unreachable)."""
    def __init__(self, message, status=0, code=None):
        super().__init__(message)
        self.status, self.code = status, code


def _call(method, path, body=None, bearer=None):
    key = os.getenv("TEKURIOUS_API_KEY", "")
    if not key:
        raise AuthError("Phone sign-in is not set up on this device.")
    headers = {"x-api-key": key, "Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as reply:
            return json.loads(reply.read() or b"{}")
    except urllib.error.HTTPError as err:
        try:
            info = json.loads(err.read() or b"{}")
        except ValueError:
            info = {}
        message = info.get("message") or f"Sign-in failed ({err.code})."
        if isinstance(message, list):
            message = "; ".join(message)
        raise AuthError(message, err.code, info.get("code"))
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AuthError("No internet. Check the Wi-Fi and try again.")


def countries():
    """[(flag, dial code), ...] from the service; never hard-coded."""
    return [(c.get("flag", ""), c["dialCode"]) for c in _call("GET", "/v1/countries/allowed")["items"]]


def send_code(phone, name=None):
    """Text a code to `phone` (E.164). A new number also needs `name`; the
    caller only passes it once the parent has agreed to the terms."""
    body = {"phone": phone}
    if name:
        body.update(displayName=name, isAdult=True, acceptTerms=True, acceptPrivacy=True)
    return _call("POST", "/v1/otp/send", body)["reqId"]


def verify(req_id, otp):
    """Sign in with the code: the service's reply (sessionToken, refreshToken,
    userId, phone). Raises AuthError (code SIGNUP_REQUIRED for a new number
    sent without a name)."""
    data = _call("POST", "/v1/otp/verify", {"reqId": req_id, "otp": otp})
    if data.get("pendingSignupId"):
        raise AuthError("This number is waiting for a guardian's approval.", 403)
    return data


def refresh(refresh_token):
    """New {sessionToken, refreshToken}; always keep the new refresh token."""
    return _call("POST", "/v1/session/refresh", {"refreshToken": refresh_token})


if __name__ == "__main__":
    # Self-check with no network: a missing key refuses cleanly.
    os.environ.pop("TEKURIOUS_API_KEY", None)
    try:
        send_code("+910")
    except AuthError as err:
        assert "not set up" in str(err)
    print("ok")
