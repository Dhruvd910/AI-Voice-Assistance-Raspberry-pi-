"""Is there internet? Answered from memory at once, checked in the background.

The screens ask this to say what still works offline (tracing, the
workbook...) instead of a voice that has gone quiet.
"""
import socket
import threading
import time

FRESH_S = 20
_state = {"online": True, "at": 0.0, "busy": False}


def _probe():
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2).close()
        online = True
    except OSError:
        online = False
    _state.update(online=online, at=time.time(), busy=False)


def online(wait=False):
    """The last answer (True until the first check says otherwise); refreshed
    in the background when older than FRESH_S, or now with wait=True."""
    if wait:
        _probe()
    elif time.time() - _state["at"] > FRESH_S and not _state["busy"]:
        _state["busy"] = True
        threading.Thread(target=_probe, daemon=True).start()
    return _state["online"]
