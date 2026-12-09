FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm AS backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt ./backend/
RUN pip install --no-cache-dir --upgrade 'pip>=26.2,<27' \
    && pip install --no-cache-dir -r backend/requirements-production.txt
COPY backend/ ./backend/
COPY --from=frontend /build/dist ./frontend/dist/
COPY deploy/start.sh ./deploy/start.sh
RUN TEST_DATABASE_URL=postgresql://build@127.0.0.1/tuitionpro_test \
    python backend/manage.py collectstatic --settings=config.test_settings --noinput \
    && useradd --system --no-create-home tuitionpro
USER tuitionpro
EXPOSE 8000
CMD ["sh", "/app/deploy/start.sh"]
