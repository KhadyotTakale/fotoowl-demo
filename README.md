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

## Demo photos

The demo uses 41 photos of one real wedding by [Goutam1962](https://commons.wikimedia.org/wiki/User:Goutam1962) on Wikimedia Commons, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0). Every photo is listed with its link in [demo_credits.csv](docs/demo_credits.csv). The photos are not stored in this repository.

```bash
uv run --project backend python scripts/download_demo_photos.py
uv run --project backend python scripts/write_photo_times.py
```
