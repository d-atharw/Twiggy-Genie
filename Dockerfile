# Stage 1: Build React frontend
FROM node:22-bookworm-slim AS frontend-builder

WORKDIR /frontend

COPY frontend/package*.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


# Stage 2: Python backend
FROM python:3.13-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

COPY evals/data/restaurants.json ./evals/data/restaurants.json
COPY evals/data/dishes.json ./evals/data/dishes.json

COPY --from=frontend-builder /frontend/dist ./frontend/dist

EXPOSE 10000

CMD ["sh", "-c", "python -m backend.scripts.seed && exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]