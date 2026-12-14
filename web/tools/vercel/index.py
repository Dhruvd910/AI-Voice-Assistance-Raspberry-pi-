"""Vercel's entry point: the whole FastAPI backend as one function. The pages
in public/ are served by Vercel directly; everything else comes here."""
import os
import sys

SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server")
os.environ.setdefault("LIZA_DIR", os.path.join(SERVER, "liza"))
os.environ.setdefault("SERVE_FRONTEND", "0")
sys.path.insert(0, SERVER)

from app import app  # noqa: E402,F401
