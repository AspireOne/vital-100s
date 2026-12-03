# syntax=docker/dockerfile:1

# Build: install the locked dependencies and the app into a virtual environment.
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# Runtime: the same Python image, without uv or the sources.
FROM python:3.14-slim
# The data volume is owned by this user, so the UID and GID must stay 10001.
ARG APP_UID=10001
RUN groupadd --gid "$APP_UID" levoit \
    && useradd --uid "$APP_UID" --gid "$APP_UID" --no-create-home --shell /usr/sbin/nologin levoit \
    && install -d -o "$APP_UID" -g "$APP_UID" -m 700 /data
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    LEVOIT_HOST=0.0.0.0 \
    LEVOIT_PORT=8765 \
    LEVOIT_DATA_DIR=/data
USER $APP_UID:$APP_UID
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${LEVOIT_PORT}/api/health', timeout=4)"
CMD ["levoit"]
