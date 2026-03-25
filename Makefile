.PHONY: up down build ingest demo fire-cpu fire-crash fire-db incidents test health clean

# ============================================================
# Core commands
# ============================================================

up: ## Start the full AIOps stack
	docker compose up -d --build
	@echo ""
	@echo "Stack starting..."
	@echo "  AIOps App:    http://localhost:8000"
	@echo "  Prometheus:   http://localhost:9090"
	@echo "  Alertmanager: http://localhost:9093"
	@echo ""
	@echo "Run 'make ingest' to index runbooks, then 'make demo' to fire an alert"

down: ## Stop everything
	docker compose down

build: ## Rebuild containers
	docker compose build --no-cache

# ============================================================
# Runbook ingestion
# ============================================================

ingest: ## Index runbooks into the vector database
	docker compose exec aiops-app python -m src.rag_pipeline.ingest --runbooks-dir /app/runbooks
	@echo "Runbooks indexed successfully"

ingest-local: ## Index runbooks locally (no Docker)
	python -m src.rag_pipeline.ingest --runbooks-dir ./runbooks

# ============================================================
# Fire alerts
# ============================================================

fire-cpu: ## Fire a HighCPUUsage alert
	bash scripts/fire_alert.sh cpu

fire-crash: ## Fire a PodCrashLooping alert
	bash scripts/fire_alert.sh crashloop

fire-db: ## Fire a DatabaseConnectionExhausted alert
	bash scripts/fire_alert.sh db

# ============================================================
# Demo workflow
# ============================================================

demo: up ## Full demo: start stack, ingest runbooks, fire an alert
	@echo "Waiting 15s for services to initialize..."
	@sleep 15
	@echo ""
	@echo "=== Indexing runbooks ==="
	docker compose exec aiops-app python -m src.rag_pipeline.ingest --runbooks-dir /app/runbooks
	@echo ""
	@echo "=== Firing HighCPUUsage alert ==="
	bash scripts/fire_alert.sh cpu
	@echo ""
	@echo "Check the AIOps app logs: docker compose logs -f aiops-app"

# ============================================================
# Monitoring
# ============================================================

incidents: ## List recent incidents
	curl -s http://localhost:8000/incidents | python3 -m json.tool

health: ## Check service health
	@echo "AIOps App:"; curl -sf http://localhost:8000/health | python3 -m json.tool 2>/dev/null || echo "  DOWN"
	@echo "Prometheus:"; curl -sf http://localhost:9090/-/healthy && echo "  UP" || echo "  DOWN"
	@echo "Alertmanager:"; curl -sf http://localhost:9093/-/healthy && echo "  UP" || echo "  DOWN"

logs: ## Tail AIOps app logs
	docker compose logs -f aiops-app

# ============================================================
# Testing
# ============================================================

test: ## Run all tests
	python -m pytest tests/ -v

# ============================================================
# Cleanup
# ============================================================

clean: ## Stop everything and remove data
	docker compose down -v
	rm -rf data/
	@echo "Cleaned"

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

.DEFAULT_GOAL := help
