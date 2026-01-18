# ═══════════════════════════════════════════════════════════════════════════
# Techia GraphRAG - Makefile
# ═══════════════════════════════════════════════════════════════════════════

.PHONY: help init install docker-up docker-down docker-logs \
        bronze-to-silver silver-to-gold build-graph build-vectorstore \
        run-api test lint format clean sample

# Default target
help:
	@echo "═══════════════════════════════════════════════════════════════════"
	@echo "  Techia GraphRAG - Aide à la Prescription Médicamenteuse"
	@echo "═══════════════════════════════════════════════════════════════════"
	@echo ""
	@echo "  SETUP:"
	@echo "    make init              - Full initialization (install + docker + buckets)"
	@echo "    make install           - Install Python dependencies with Poetry"
	@echo "    make docker-up         - Start all Docker services"
	@echo "    make docker-down       - Stop all Docker services"
	@echo ""
	@echo "  DATA PIPELINE:"
	@echo "    make sample            - Extract sample data (1000 medications)"
	@echo "    make ingest            - Load data to MinIO bronze layer"
	@echo "    make bronze-to-silver  - Transform Bronze → Silver"
	@echo "    make silver-to-gold    - Transform Silver → Gold"
	@echo "    make build-graph       - Build Neo4j knowledge graph"
	@echo "    make build-vectorstore - Index documents in Qdrant"
	@echo "    make pipeline          - Run full data pipeline"
	@echo ""
	@echo "  API:"
	@echo "    make run-api           - Start FastAPI server"
	@echo ""
	@echo "  DEVELOPMENT:"
	@echo "    make test              - Run tests with pytest"
	@echo "    make lint              - Lint code with ruff"
	@echo "    make format            - Format code with black"
	@echo "    make clean             - Clean generated files"
	@echo ""

# ─────────────────────────────────────────────────────────────────────────────
# Setup Commands
# ─────────────────────────────────────────────────────────────────────────────

init: install docker-up init-buckets
	@echo "✅ Initialization complete!"
	@echo "   MinIO Console: http://localhost:9001"
	@echo "   Neo4j Browser: http://localhost:7474"
	@echo "   Qdrant Dashboard: http://localhost:6333/dashboard"

install:
	@echo "📦 Installing dependencies..."
	poetry install

docker-up:
	@echo "🐳 Starting Docker services..."
	docker-compose up -d
	@echo "⏳ Waiting for services to be healthy..."
	@sleep 10

docker-down:
	@echo "🐳 Stopping Docker services..."
	docker-compose down

docker-logs:
	docker-compose logs -f

init-buckets:
	@echo "🪣 Creating MinIO buckets..."
	poetry run python -m src.ingestion.minio_client --init

# ─────────────────────────────────────────────────────────────────────────────
# Data Pipeline Commands
# ─────────────────────────────────────────────────────────────────────────────

sample:
	@echo "📊 Extracting sample data (1000 medications)..."
	poetry run python -m src.ingestion.extract_sample --count 1000

ingest:
	@echo "📥 Loading data to MinIO..."
	poetry run python -m src.ingestion.load_scraped_json

bronze-to-silver:
	@echo "🔄 Transforming Bronze → Silver..."
	poetry run python -m src.medallion.bronze_to_silver

silver-to-gold:
	@echo "🔄 Transforming Silver → Gold..."
	poetry run python -m src.medallion.silver_to_gold

build-graph:
	@echo "🕸️ Building Neo4j knowledge graph..."
	poetry run python -m src.graph.build_graph_from_gold

build-vectorstore:
	@echo "🔍 Indexing documents in Qdrant..."
	poetry run python -m src.vectorstore.index_gold_docs

pipeline: ingest bronze-to-silver silver-to-gold build-graph build-vectorstore
	@echo "✅ Full pipeline complete!"

# ─────────────────────────────────────────────────────────────────────────────
# API Commands
# ─────────────────────────────────────────────────────────────────────────────

run-api:
	@echo "🚀 Starting FastAPI server..."
	poetry run uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

# ─────────────────────────────────────────────────────────────────────────────
# Development Commands
# ─────────────────────────────────────────────────────────────────────────────

test:
	@echo "🧪 Running tests..."
	poetry run pytest -v --cov=src --cov-report=term-missing

lint:
	@echo "🔍 Linting code..."
	poetry run ruff check src tests

format:
	@echo "✨ Formatting code..."
	poetry run black src tests
	poetry run ruff check --fix src tests

clean:
	@echo "🧹 Cleaning up..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .coverage htmlcov/ 2>/dev/null || true
