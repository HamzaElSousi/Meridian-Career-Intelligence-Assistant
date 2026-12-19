.PHONY: test api web

test:
	cd backend && python -m pytest -q
	cd frontend && npm test && npm run typecheck

api:
	cd backend && uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev
