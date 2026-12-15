FROM ghcr.io/astral-sh/uv:0.12.15 AS uv

FROM python:3.15.3-slim-bookworm AS api
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
COPY --from=uv /uv /usr/local/bin/uv
COPY .python-version pyproject.toml uv.lock ./
COPY backend/ backend/
COPY packages/core/ packages/core/
RUN uv sync --locked --no-dev --no-editable --package mealbasket-api
USER 65532:65532
EXPOSE 8000
CMD ["sh", "-ec", "alembic -c backend/alembic.ini upgrade head && exec granian --interface asgi --host 0.0.0.0 --port 8000 mealbasket_api.app:app"]

FROM node:24.21.0-alpine AS web-build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.28-alpine AS web
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=web-build /app/dist/ /usr/share/nginx/html/
EXPOSE 8080
