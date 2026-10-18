# Resume Optimizer

.PHONY: run backend frontend install

install:
	pip install -r backend/requirements.txt
	cd frontend && npm install --legacy-peer-deps

backend:
	cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

frontend:
	cd frontend && npm run dev

run:
	@echo "Starting backend and frontend..."
	@start cmd /k "cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
	@start cmd /k "cd frontend && npm run dev"
	@echo "Backend: http://127.0.0.1:8000"
	@echo "Frontend: http://127.0.0.1:5173"
	@echo "API docs: http://127.0.0.1:8000/docs"
