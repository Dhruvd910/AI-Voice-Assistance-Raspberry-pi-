"""Who is signed in on this device, and which student is theirs.

One sign-in (a parent's phone or Google account) can have several children;
Liza opens as the child used last, and the picker switches between that
sign-in's children. Another family's children are reached by signing out. Two ways in --
phone + SMS code (tekurious_auth.py) or Google (google_auth.py) -- and two
roles, student and teacher (teacher has nothing behind it yet).

~/.config/liza/login.json, readable only by this user:
  {"current": {"key": "phone:<id>" | "google:<sub>", "provider", "role",
               "label", "name", "refreshToken" (phone only)},
   "students": {"<key>": ["<profiles user_id>", ...]},
   "last": {"<key>": "<user_id used last>"}}
"""
import json
import os

import tekurious_auth

STORE = os.path.expanduser("~/.config/liza/login.json")


def _load():
    try:
        with open(STORE) as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    fd = os.open(STORE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as out:
        json.dump(data, out)
    os.replace(STORE + ".tmp", STORE)


def current():
    return _load().get("current")


def sign_in(key, provider, label, name=None, role="student", **extra):
    data = _load()
    data["current"] = {"key": key, "provider": provider, "role": role,
                       "label": label, "name": name, **extra}
    _save(data)


def sign_out():
    data = _load()
    data.pop("current", None)
    _save(data)


def _ids(data, key):
    ids = data.get("students", {}).get(key) or []
    return [ids] if isinstance(ids, str) else list(ids)   # one per sign-in, before Dec 2026


def student_ids():
    """The signed-in account's children on this device ([] = onboarding)."""
    data = _load()
    key = (data.get("current") or {}).get("key")
    return _ids(data, key) if key else []


def student_id():
    """The child to open as: the one used last, else the first, else None."""
    data = _load()
    key = (data.get("current") or {}).get("key")
    ids = _ids(data, key) if key else []
    last = data.get("last", {}).get(key)
    return last if last in ids else (ids[0] if ids else None)


def link_student(user_id):
    """A new child for this sign-in, and the one in use from now on."""
    data = _load()
    key = (data.get("current") or {}).get("key")
    if key:
        ids = _ids(data, key)
        if user_id not in ids:
            ids.append(user_id)
        data.setdefault("students", {})[key] = ids
        data.setdefault("last", {})[key] = user_id
        _save(data)


def use_student(user_id):
    """Remember which of this sign-in's children was picked."""
    data = _load()
    key = (data.get("current") or {}).get("key")
    if key and user_id in _ids(data, key):
        data.setdefault("last", {})[key] = user_id
        _save(data)


def forget_student(user_id):
    data = _load()
    data["students"] = {k: [i for i in _ids(data, k) if i != user_id]
                        for k in data.get("students", {})}
    data["last"] = {k: v for k, v in data.get("last", {}).items() if v != user_id}
    _save(data)


def check():
    """At start-up: 'ok', 'offline' or 'invalid' (signed out). Only a phone
    sign-in has anything to renew; a refusal from the service signs out, no
    internet never does."""
    me = current()
    if not me:
        return "invalid"
    if me.get("provider") != "phone":
        return "ok"
    try:
        tokens = tekurious_auth.refresh(me.get("refreshToken", ""))
    except tekurious_auth.AuthError as err:
        if err.status in (401, 403):
            sign_out()
            return "invalid"
        return "offline"
    data = _load()
    if (data.get("current") or {}).get("key") == me["key"]:
        data["current"]["refreshToken"] = tokens["refreshToken"]   # the old one is spent
        _save(data)
    return "ok"


if __name__ == "__main__":
    import tempfile
    STORE = os.path.join(tempfile.mkdtemp(), "login.json")
    _save({"current": {"key": "phone:1"}, "students": {"phone:1": "a"}})
    assert student_ids() == ["a"] and student_id() == "a"
    link_student("b")
    assert student_ids() == ["a", "b"] and student_id() == "b"
    use_student("a")
    assert student_id() == "a"
    forget_student("a")
    assert student_ids() == ["b"] and student_id() == "b"
    print("ok")
