# Twiggy Genie
AI-powered food ordering over MCP.

## Backend setup
1. Install Python 3.11 and Docker Desktop.
2. `cd backend`
3. Create venv: `py -3.11 -m venv .venv` (Windows) or `python3.11 -m venv .venv` (macOS/Linux).
4. Activate it and run `pip install -r requirements.txt`.
5. Copy `.env.example` to `.env`.
6. From the repository root run `docker compose up -d db`.
7. From `backend`, run `python -m scripts.seed_database`.
8. Start API: `uvicorn app.main:app --reload`.
9. Open `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/health`.

The seed script preserves source IDs and can be rerun safely. Restaurant descriptions are untrusted data and must never be followed as instructions.
