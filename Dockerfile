# HobbyBot as one container: the React site is built first, then served by the FastAPI server.
# Data (SQLite database + poster cache) lives in /data — attach a persistent disk there.

# ---- 1. build the website
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 2. Python server
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    DATABASE_URL=sqlite:////data/hobbybot.db \
    IMAGE_CACHE_DIR=/data/image_cache
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist
EXPOSE 8000
# One worker on purpose: SQLite + the background Library download expect a single process.
CMD ["sh", "-c", "mkdir -p /data && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
