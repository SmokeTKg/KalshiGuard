.PHONY: install dev-backend dev-frontend test test-backend test-frontend lint typecheck migrate train-model rollback-model clean

install:
	cd backend && python -m venv .venv && ./.venv/Scripts/python -m pip install -e ".[dev]"
	cd frontend && npm install

dev-backend:
	cd backend && ./.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && ./.venv/Scripts/python -m pytest -v

test-frontend:
	cd frontend && npm run test

lint:
	cd backend && ./.venv/Scripts/python -m ruff check .
	cd frontend && npm run lint

typecheck:
	cd backend && ./.venv/Scripts/python -m mypy app
	cd frontend && npm run typecheck

migrate:
	cd backend && ./.venv/Scripts/python -m alembic upgrade head

audit-read-only:
	cd backend && ./.venv/Scripts/python -m pytest tests/test_read_only_guard.py -v

train-model:
	cd backend && ./.venv/Scripts/python -m scripts.train_model

rollback-model:
	cd backend && ./.venv/Scripts/python -m scripts.rollback_model --list

clean:
	rm -rf backend/.venv frontend/node_modules frontend/dist backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache
