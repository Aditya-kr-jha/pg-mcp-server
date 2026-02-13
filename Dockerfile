# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: Builder — install dependencies into a virtual-env
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.13-slim AS builder

# Avoid interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Install build-time system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
ENV POETRY_VERSION=2.1.1
RUN pip install --no-cache-dir "poetry==$POETRY_VERSION"

WORKDIR /build

# Copy dependency manifests first (maximise Docker layer cache)
COPY pyproject.toml poetry.lock ./

# Export production deps to requirements.txt, then install into a venv
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN poetry export --without dev --format requirements.txt --output requirements.txt && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source into builder (for any build-time needs)
COPY app/ ./app/

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Runtime — lean final image
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Install runtime-only system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid appuser --shell /bin/bash --create-home appuser

# Copy virtual-env from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Set working directory
WORKDIR /opt/app

# Copy application source
COPY app/ ./app/
COPY scripts/ ./scripts/

# Ensure correct ownership
RUN chown -R appuser:appuser /opt/app

# Switch to non-root user
USER appuser

# Expose the default application port
EXPOSE 8000

# Health check — hits the FastAPI /health endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Start uvicorn with workers scaled to available CPU cores
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers $(nproc)"]
