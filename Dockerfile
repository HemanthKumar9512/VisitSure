# One image for hosting: the built page and the API on one port.
FROM node:24-alpine AS page
WORKDIR /page
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /srv/backend
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 EMBEDDINGS=gemini MALLOC_ARENA_MAX=2
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY data /srv/data
COPY backend/app ./app
COPY --from=page /page/dist /srv/frontend/dist
RUN useradd --no-create-home visitsure && mkdir -p /srv/.cache && chown visitsure /srv/.cache
USER visitsure
CMD ["sh", "-c", "exec uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
