# syntax=docker/dockerfile:1.7
FROM python:3.15-slim-trixie AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN pip install --no-cache-dir uv && python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"

COPY backend/pyproject.toml /build/pyproject.toml
COPY scrapers/pyproject.toml /build/scrapers/pyproject.toml
COPY scrapers/src /build/scrapers/src
# Install dependencies only first for better Docker layer caching
RUN mkdir -p /build/apps /build/config && \
    uv pip install --python /opt/venv/bin/python -r /build/pyproject.toml && \
    uv pip install --python /opt/venv/bin/python /build/scrapers

FROM builder AS builder-dev
COPY scrapers/pyproject.toml /scrapers/pyproject.toml
COPY scrapers/src /scrapers/src
RUN uv pip install --python /opt/venv/bin/python \
    "pytest>=8.3" "pytest-django>=4.9" "ruff>=0.8" "pip-audit>=2.7" && \
    uv pip install --python /opt/venv/bin/python -e /scrapers --no-deps

FROM python:3.15-slim-trixie AS runtime-base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}"

# System geospatial libraries for GeoDjango (identical packages on linux/amd64 and linux/arm64)
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils \
    curl \
    gdal-bin \
    libgeos-dev \
    libpq5 \
    libproj-dev \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 appuser && \
    useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

FROM runtime-base AS dev

ENV RUFF_CACHE_DIR=/tmp/.ruff_cache

COPY --from=builder-dev /opt/venv /opt/venv
COPY --chown=appuser:appuser scrapers /scrapers
COPY --chown=appuser:appuser backend /app

RUN mkdir -p /app/staticfiles && chown -R appuser:appuser /app

USER appuser
EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM runtime-base AS prod

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appuser backend /app

RUN mkdir -p /app/staticfiles && \
    chown -R appuser:appuser /app && \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    DJANGO_SECRET_KEY=build-time-only-not-used-at-runtime-0123456789 \
    DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -sf http://127.0.0.1:8000/api/health || exit 1

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "2", "--timeout", "60"]
