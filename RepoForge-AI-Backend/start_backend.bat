@echo off
if not exist .venv (
  py -3.11 -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo If this is your first run, edit .env and add your OpenAI API key (optional for the demo).
uvicorn app.main:app --reload --port 8000
