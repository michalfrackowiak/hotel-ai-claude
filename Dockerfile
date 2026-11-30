# ──────────────────────────────────────────────────────────────────────
# BUILD STAGE — install deps, run collectstatic, keep build tools
# ──────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_USER=appuser

WORKDIR /app

# Create non-root user (same uid/gid as host for easy volume mapping)
RUN groupadd --gid 1000 appgroup \
    && useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home $APP_USER

# Install system deps (ffmpeg + libsndfile for voice/TTS fallbacks, su-exec)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        libsndfile1 \
        su-exec \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for pip caching
COPY requirements.txt .

# Install Python deps
# NOTE: django-openline is installed via -e ./django-openline in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code for build-time operations
COPY . /app

# Collect static files
RUN python manage.py collectstatic --noinput || true

# ──────────────────────────────────────────────────────────────────────
# RUNTIME STAGE — minimal image: python + deps + system pkgs + app
# ──────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_USER=appuser

WORKDIR /app

# Create non-root user
RUN groupadd --gid 1000 appgroup \
    && useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home $APP_USER

# System runtime dependencies (ffmpeg/libsndfile/su-exec + libshared)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        libsndfile1 \
        su-exec \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed python packages + interpreter bin from build stage
COPY --from=build /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=build /usr/local/bin /usr/local/bin

# Copy application code
COPY --from=build /app /app

# Switch to non-root user
USER $APP_USER

# Health check — unauthenticated probe
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health/ || exit 1

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", "hotel_ai.wsgi:application"]