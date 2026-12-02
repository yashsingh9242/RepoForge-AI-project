@echo off
setlocal
echo Launching RepoForge AI Backend and Frontend...
start "RepoForge Backend" cmd /k "cd /d %~dp0RepoForge-AI-Backend && if not exist .venv (python -m venv .venv) && call .venv\Scripts\activate.bat && if not exist .env (copy .env.example .env) && uvicorn app.main:app --reload --port 8000"
start "RepoForge Frontend" cmd /k "cd /d %~dp0RepoForge-AI-Frontend && if not exist node_modules (npm install) && npm run dev"
echo Backend:  http://localhost:8000/docs
echo Frontend: http://localhost:5173
