.PHONY: help setup test benchmark seed run docker-up docker-down

help:
	@echo "AXIOM — Continuous Safety. Measurable Trust."
	@echo "  make setup      Create .venv and install pinned backend + frontend deps"
	@echo "  make test       Run full pytest suite"
	@echo "  make benchmark  Execute performance & scalability benchmarks"
	@echo "  make seed       Generate synthetic data and seed local DB"
	@echo "  make run        Seed DB and start backend + frontend locally"
	@echo "  make docker-up  Start full stack via docker compose up --build"

setup:
	python3 -m venv .venv
	.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm ci

test:
	cd backend && ../.venv/bin/pytest -v

benchmark:
	.venv/bin/python benchmarks/run_benchmarks.py

seed:
	.venv/bin/python data/synthetic/generate_dataset.py
	.venv/bin/python scripts/seed_data.py

run:
	@if [ ! -d ".venv" ] || [ ! -d "frontend/node_modules" ]; then $(MAKE) setup; fi
	@$(MAKE) seed
	@echo "Starting AXIOM backend on :8000 and frontend on :5173..."
	@(cd backend && PYTHONPATH=. ../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

docker-up:
	docker compose up --build

docker-down:
	docker compose down -v
