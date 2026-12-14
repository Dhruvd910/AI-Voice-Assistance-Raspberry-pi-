# The backend for Cloud Run. deploy.sh assembles the build folder: this
# directory plus the Liza modules it reuses, in liza/ (see liza.py).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LIZA_DIR=/app/liza \
    SERVE_FRONTEND=0 \
    PORT=8080

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Cloud Run sends PORT; one worker per instance, Cloud Run adds instances.
CMD exec uvicorn app:app --host 0.0.0.0 --port ${PORT}
