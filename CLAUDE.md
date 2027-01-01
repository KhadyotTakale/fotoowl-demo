# AI Wedding Album Maker

Turns a couple's chosen wedding photos into a premium album arranged by ceremony. An AI art director improves the pages, and the user can change the album by typing.

This is a portfolio demo. It runs on a MacBook Air M5 (16 GB) and is shown in a 2-minute video. It must cost nothing to run.

## Read before working

- `docs/PROJECT.md`: what we are building, for whom, and what is out of scope
- `docs/ARCHITECTURE.md`: tech stack, AI pipeline, data formats, rules and design decisions
- `docs/PHASES.md`: each phase broken into small problems and tasks, with progress
- `docs/DATA.md`: which photos we use for the demo and for testing, and the rules for them

Read `docs/PHASES.md` at the start of every session to see which phase is active. Then tell me in two or three lines what is done and what comes next.

## The main rule

**AI understands and suggests. Code decides and changes.**

- AI output never reaches the album, database or screen without a Pydantic check and a rules check.
- An LLM never writes layout, HTML, CSS or coordinates. It only picks from a fixed list of actions.
- If an AI call fails or gives a bad answer, the last good album stays as it is.

## Code rules

- Backend: Python 3.11 or newer, FastAPI, type hints, Pydantic models for all inputs and outputs.
- Frontend: Next.js (App Router), TypeScript, Tailwind CSS.
- Keep each AI step in its own module with one clear input and output, so it can be run and tested alone.
- Put model names, prompts and thresholds in one config file. Never scatter them through the code.
- Save the result of every slow step. Re-running an album must reuse saved results.
- Tests must not call Groq or Gemini. Use saved sample answers.
- All photo saving and reading goes through one storage module. No other code opens photo files directly.
- Data: PostgreSQL with pgvector. Change tables only with an Alembic migration.
- Photos: S3 through `boto3`, and only in the storage module. Locally this is SeaweedFS.
- Long work runs in a Celery worker, never inside an API request.
- Services start with Docker Compose. For speed on the Mac, the API, worker and website may run outside Docker.
- Prefer simple code. Do not add LangChain, MongoDB or Kubernetes.
- We are moving to this setup in phase 9. Its ticked tasks in `docs/PHASES.md` show which parts are built.

## Never do these

- Never commit photos, `.env`, model files or the database. Add them to `.gitignore` in phase 0.
- Never print or log API keys.
- Never change or delete original photos. Work on copies.
- Never connect to a real AWS account. The S3 server runs on the laptop.
- Never use a service that needs a credit card or could charge money. Ask me first if one seems necessary.
- Never send original photos to an online AI. Only text details and rendered album pages may be sent to Groq or Gemini.
- Never invent test results or accuracy numbers. Report only what we measured, with the number of photos used.
- Never present the open-licence demo photos as our own, and never show them without credit (see `docs/demo_credits.csv`). Never present results on them as the app's accuracy.
- Never let the app read `docs/demo_photos.csv` or guess from file names. That file is only for the time script and tests.

## Commands

Run these from the project folder.

| Work | Command |
|---|---|
| Install | `(cd backend && uv sync)` and `(cd frontend && npm ci)` |
| Add keys | `cp .env.example .env`, then fill it in |
| Download the models (about 650 MB) | `uv run --project backend python scripts/download_models.py` |
| Check every AI model | `uv run --project backend python scripts/check_ai.py photo_with_a_face.jpg` |
| Start PostgreSQL, Redis and S3 | `docker compose up -d --wait` |
| Make or update the tables and the bucket | `cd backend && uv run python -m app.prepare` |
| Add a migration after changing `tables.py` | `cd backend && uv run alembic revision --autogenerate -m "What changed"`, then read it |
| Start the API | `cd backend && uv run uvicorn app.main:app --reload` |
| Start the photo worker | `cd backend && uv run celery -A app.worker worker --pool solo --queues photos --hostname photos@%h` |
| Start the art director's worker | `cd backend && uv run celery -A app.worker worker --pool solo --queues review --hostname review@%h` |
| Start the frontend | `cd frontend && npm run dev`, then open http://localhost:3000 |
| Download the demo photos | `uv run --project backend python scripts/download_demo_photos.py` |
| Put times into the demo photos | `uv run --project backend python scripts/write_photo_times.py` |
| Test the backend | `cd backend && uv run ruff check . ../scripts && uv run ruff format --check . ../scripts && uv run pytest` |
| Test the frontend | `cd frontend && npm run lint && npm run build` |
