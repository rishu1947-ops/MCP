.PHONY: help dev prod down logs test lint typecheck format seed benchmark smoke clean

# ── Default ───────────────────────────────────────────────────────────────────
help:
	@echo "Synapse — available commands:"
	@echo ""
	@echo "  Development"
	@echo "  make dev          Start all services with hot reload"
	@echo "  make down         Stop all services"
	@echo "  make logs         Tail logs from all services"
	@echo "  make logs s=api   Tail logs from a specific service"
	@echo ""
	@echo "  Production"
	@echo "  make prod         Start production stack"
	@echo "  make build        Build all Docker images"
	@echo ""
	@echo "  Quality"
	@echo "  make test         Run all tests"
	@echo "  make lint         Run ruff linter"
	@echo "  make typecheck    Run mypy"
	@echo "  make format       Auto-format with ruff"
	@echo ""
	@echo "  Data & Ops"
	@echo "  make seed         Seed ChromaDB knowledge base"
	@echo "  make benchmark    Run latency + cache benchmarks"
	@echo "  make smoke        Post-deploy smoke test"
	@echo "  make clean        Remove all containers and volumes"

# ── Development ───────────────────────────────────────────────────────────────
dev:
	@cp -n .env.example .env 2>/dev/null || true
	docker compose -f docker-compose.dev.yml up --build

down:
	docker compose -f docker-compose.dev.yml down

logs:
ifdef s
	docker compose -f docker-compose.dev.yml logs -f $(s)
else
	docker compose -f docker-compose.dev.yml logs -f
endif

# ── Production ────────────────────────────────────────────────────────────────
prod:
	docker compose up -d

build:
	docker compose build --parallel

# ── Quality ───────────────────────────────────────────────────────────────────
test:
	pytest tests/ mcp_server/tests/ agents/tests/ api/tests/ \
		-v --tb=short --cov=. --cov-report=term-missing

test-unit:
	pytest mcp_server/tests/ agents/tests/ api/tests/ -v --tb=short

test-integration:
	pytest tests/ -v --tb=short -m integration

lint:
	ruff check mcp_server/src agents/src api/src shared/src

typecheck:
	mypy mcp_server/src agents/src api/src shared/src \
		--ignore-missing-imports --strict

format:
	ruff format mcp_server/src agents/src api/src shared/src
	ruff check --fix mcp_server/src agents/src api/src shared/src

# ── Data & Ops ────────────────────────────────────────────────────────────────
seed:
	docker compose -f docker-compose.dev.yml exec mcp-server \
		python /app/scripts/seed_kb.py

benchmark:
	python scripts/benchmark.py

smoke:
	python scripts/smoke_test.py

clean:
	docker compose down -v --remove-orphans
	docker compose -f docker-compose.dev.yml down -v --remove-orphans
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
