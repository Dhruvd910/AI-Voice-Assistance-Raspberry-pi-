# Liza's web backend on the AWS server (Lightsail, Mumbai). deploy_aws.sh puts
# the backend and the device modules it reuses in server/ next to this file.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LIZA_DIR=/app/liza \
    SERVE_FRONTEND=0

WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server/ .

# Two workers on the two CPUs; the pages and media are Caddy's, not ours.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8090", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
