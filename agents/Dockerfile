# ── Base ──────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src:/app/shared_src

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN addgroup --system synapse && adduser --system --ingroup synapse synapse

# ── Dependencies ──────────────────────────────────────────────────────────────
FROM base AS deps
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e ".[dev]"

# ── Development ───────────────────────────────────────────────────────────────
FROM deps AS development
ENV LOG_LEVEL=DEBUG
USER synapse
CMD ["uvicorn", "synapse_agents.main:app", "--host", "0.0.0.0", "--port", "8002", "--reload"]

# ── Production ────────────────────────────────────────────────────────────────
FROM deps AS production
COPY src/ /app/src/
RUN chown -R synapse:synapse /app
USER synapse
EXPOSE 8002
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8002/health || exit 1
CMD ["uvicorn", "synapse_agents.main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "2"]
