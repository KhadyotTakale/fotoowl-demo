# AI Wedding Album Maker

Turns a couple's chosen wedding photos into an album arranged by ceremony. An AI art director reviews the pages, and the album can be changed by typing.

**Status:** in development. See [the phases](docs/PHASES.md) for what is done, and [the architecture](docs/ARCHITECTURE.md) for how it is designed.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js 24.

Backend, in one terminal:

```bash
cd backend
uv sync
uv run python ../scripts/download_models.py  # once, about 650 MB
uv run uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The page should say "Backend connected".

## Check the code

```bash
cd backend && uv run ruff check . ../scripts && uv run ruff format --check . ../scripts && uv run pytest
cd frontend && npm run lint && npm run build
```

The same checks run on GitHub after every push.
