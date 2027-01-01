# AI Wedding Album Maker

A couple gets hundreds of wedding photos and never makes the album. This app takes the photos they chose and turns them into a printable album, arranged by ceremony. An AI art director reviews each page, and the album can be changed by typing in any language.

**The main rule: AI understands and suggests. Code decides and changes.** An LLM never writes layout or coordinates. It picks from a short list of actions, and code checks every answer before the album changes.

**Status:** the app works from upload to print files. The story plan, the art director and typed changes run with the real models. Their quality is not measured with people yet. See [the phases](docs/PHASES.md).

## How it works

```mermaid
flowchart TD
    A[ZIP of chosen photos] --> B[Clean copies and photo times]
    B --> C[OpenCLIP: ceremony and repeats]
    C --> D[YuNet and SFace: faces, grouped by person]
    D --> P[The user names the people]
    P --> E[LLM plans the story, from text only]
    E --> F{Code checks the plan}
    F --> G[Layout engine: no face is cut or on the fold]
    G --> H[Album]
    H --> I[Art director looks at a page and picks one fix]
    H --> J[A typed message becomes one action]
    I --> K{Code checks and applies it}
    J --> K
    K --> H
    H --> L[Print JPGs, 36 x 12 inches at 300 dpi]
```

The parts that run:

```mermaid
flowchart LR
    W[Website: Next.js] --> A[API: FastAPI]
    A -->|job: album ID| Q[(Redis queues)]
    Q --> P[Photo worker: OpenCLIP, faces, layout, print]
    Q --> R[Review worker: art director]
    A --> D[(PostgreSQL with pgvector)]
    A --> S[(S3 storage)]
    P --> D & S
    R --> D & S
```

The API never does long work itself, so the screens stay fast and workers can be added. If a worker stops, another one continues from the last finished step.

| Part | Built with |
|---|---|
| Screens | Next.js, TypeScript, Tailwind CSS |
| Backend | FastAPI, Pydantic, Celery workers |
| Data | PostgreSQL with pgvector, Redis for waiting jobs, S3 storage (SeaweedFS on the laptop) |
| On the laptop | OpenCLIP, YuNet, SFace, DBSCAN |
| Online, free plans | GPT-OSS 120B and Qwen on Groq, Gemini as backup |
| Art director loop | LangGraph |

Original photos never leave the laptop. Only text details and pictures of finished pages go to an online AI. More in [the architecture](docs/ARCHITECTURE.md).

## Run it

You need [Docker](https://docs.docker.com/get-started/get-docker/), [uv](https://docs.astral.sh/uv/) and Node.js 24. API keys are optional: without them, the album uses a simple plan, and the art director and typed changes do not work.

```bash
cp .env.example .env  # then add free Groq and Gemini keys
```

Set it up once. Run `app.prepare` again after an update, because it also updates the tables:

```bash
docker compose up -d --wait                      # PostgreSQL, Redis and the S3 server
cd backend
uv sync
uv run playwright install --only-shell chromium  # takes pictures of the pages
uv run python ../scripts/download_models.py      # about 650 MB
uv run python -m app.prepare                     # makes the tables and the photo bucket
```

Then start four programs in the `backend` and `frontend` folders, each in its own terminal:

```bash
uv run uvicorn app.main:app --reload             # the API
uv run celery -A app.worker worker --pool solo --queues photos --hostname photos@%h
uv run celery -A app.worker worker --pool solo --queues review --hostname review@%h
```

```bash
cd frontend
npm ci
npm run dev
```

**Or run everything in Docker**, without uv and Node.js. Stop the four programs above first, because both ways use the same ports. Sorting the photos is slower on a Mac, because Docker cannot use its graphics chip:

```bash
docker compose --profile app up -d --build --wait
```

Open http://localhost:3000 and drop in photos, or one ZIP. If the demo photos below are on your computer, one click on "Try a real wedding" makes a sample album. The art director and the print files need the frontend on port 3000.

## What we measured

### Finding the ceremony, on photos the app had never seen

151 open-licence photos from 108 weddings, each looked at alone, without the time rule. None is from the demo wedding or was used to choose a setting. One person labelled them, using the picture and its title.

| Ceremony | Found | Right when the app says it |
|---|---|---|
| Mehndi | 29 of 29 | 29 of 34 |
| Shaadi | 75 of 77 | 75 of 93 |
| Haldi | 22 of 43 | 22 of 23 |
| Bidaai | 0 of 2, too few to judge | |
| Reception | no photos found | |
| **All** | **126 of 151 (83%)** | |

- With other weddings, the result would probably be between 76% and 90%.
- Haldi is the weak point: 16 of the 21 missed photos were called shaadi.
- The app asks the user to check a photo when it is unsure, but it was sure about 21 of its 25 mistakes.
- We also trained a small model on the same photos, tested only on weddings it had not seen. It got 124 of 151 (82%), so the app does not use it.

`scripts/download_test_photos.py` gets the photos listed in `docs/ceremony_photos.csv`, with their authors and licences, and `scripts/measure_ceremony.py` prints these numbers.

### On the demo photos

On the 41 demo photos. **These photos were also used to choose the settings, so this is not the accuracy of the app.**

| What | Result |
|---|---|
| Correct ceremony, with the time rule | 40 of 41 |
| Repeat pairs found | 12 of 15, with no wrong pairs |
| Faces of the bride in one group | 36 of 37 that were large enough to compare |

`scripts/compare_demo.py` prints these numbers.

## Known weaknesses

- Haldi photos are often taken for shaadi. The user can correct them with one click.
- Whole albums were tried with one wedding only, with two ceremonies: haldi and shaadi.
- Very similar photos are missed when they fall just under the limit, so two can land on one page.
- Only faces that YuNet finds are protected from being cut.
- The art director's score is an AI's opinion, not proof that a page is better.
- iPhone HEIC photos do not work yet, and an album cannot be deleted in the app.
- The app knows only the people the user named, and a person seen in just one photo cannot be named.

## Before real users

It has run on one laptop only. A real product also needs login and an owner for each album, limits for each user, backups, alarms on the metrics, and a test with many users at once.

On AWS, the parts would be RDS, S3, ElastiCache and containers, with CloudWatch for logs and metrics.

## Check the code

```bash
cd backend && uv run ruff check . ../scripts && uv run ruff format --check . ../scripts && uv run pytest
cd frontend && npm run lint && npm run build
```

The tests need the three services from `docker compose up -d --wait`. They use a database and a bucket of their own. The same checks run on GitHub after every push.

## Demo photos

The demo uses 41 photos of one real wedding by [Goutam1962](https://commons.wikimedia.org/wiki/User:Goutam1962) on Wikimedia Commons, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0). Every photo is listed with its link in [demo_credits.csv](docs/demo_credits.csv). The photos are not stored in this repository.

```bash
uv run --project backend python scripts/download_demo_photos.py
uv run --project backend python scripts/write_photo_times.py
(cd data/demo_timed && zip -q ../demo.zip *.jpg)  # used by "Try a real wedding", which also shows the credit
```

All 41 are large enough for print: no photo in the demo album falls below 150 dots an inch.
