# Architecture

**This describes the setup we are moving to in phase 9.** The ticked tasks of phase 9 in `docs/PHASES.md` show which parts are built. The version before the move, with SQLite, files and threads, is saved as the Git tag `v1-laptop`.

## The parts

```
Next.js screen
      |
   FastAPI ------------ Request checks (safe ZIP, no double clicks)
      |
    Redis ------------- Waiting jobs, in two queues: photos and review
      |
Celery workers
      |
Pipeline runner (plain code: runs each step in order and saves it)
      |
      +-- Photo analysis ------ models on the Mac: OpenCLIP, YuNet, SFace
      +-- Story planner ------- GPT-OSS, then plan and layout rules
      +-- Art director agent -- page picture, Qwen, LangGraph loop
      +-- Chat editor --------- GPT-OSS, then action rules

Shared by all: AI client (Groq, Gemini backup, answer cache), PostgreSQL with pgvector,
               storage module (S3)
Beside it: logs and metrics, page reviews, AI test suite
Result: page-turning album and print JPGs
```

Only the art director is called an agent, because it checks its own work and tries again. The other three do one job and stop.

The chat editor is the one AI part that answers inside the request, because the user is waiting for it.

## The whole flow

```
ZIP upload
   |
1. Clean photos          code       upright, small copy, time taken
   |
2. Embeddings            AI         OpenCLIP: 512 numbers per photo
   |
3. Ceremony              AI + code  compare with descriptions, use time if unsure
   |
4. Repeats               code       similar and close in time: keep the sharpest
   |
5. People                AI + you   find faces, group them, name each group once
   |
6. Story                 AI + code  LLM plans the pages from text, code checks it
   |
7. Layout                code       choose a template that cuts no face
   |
8. Art director          AI + code  look, score, fix, look again
   |
9. Output                code       page-turning album and print JPGs

Typed change:  message -> LLM picks an action -> code finds photos, checks, updates
```

Every step saves its result. If step 6 fails, restart from step 6 and not from the upload.

## Folders

```
backend/
  app/
    main.py            API endpoints
    config.py          models, prompts, thresholds
    checks.py          request checks
    runner.py          pipeline runner
    storage.py         the only code that reads and writes photo files (S3)
    database.py        PostgreSQL and pgvector
    tables.py          the PostgreSQL tables
    jobs.py            sends work to the two queues
    worker.py          Celery: starts the pipeline runner for each job
    prepare.py         updates the tables and makes the bucket
    watch.py           logs, metrics and request IDs
    ai_client.py       Groq, Gemini backup, retry, cache
    models.py          Pydantic models
    steps/             clean, embed, ceremony, repeats, people, story, layout, art_director
    chat.py            message to action, search by meaning
    actions.py         apply_action
  migrations/          Alembic: one file for each change to the tables
  tests/
frontend/              Next.js: upload, results, people, album, chat, page templates
scripts/               download models, check AI, write photo times
compose.yaml           starts all services with Docker
data/                  demo and test photos, not in Git
models/                downloaded AI models, not in Git
docs/
```

## Tech stack

| Technology | Work | Why this one |
|---|---|---|
| FastAPI + Pydantic | API, background work, checking AI answers | All the AI code is Python |
| PostgreSQL | Photo details, people, album versions, saved AI answers | Many servers and workers can use it at the same time |
| pgvector | Stores embeddings and finds similar ones with SQL | Embeddings stay next to the photo details, so one query can filter and rank. No second database to run |
| SQLAlchemy + Alembic | Database access, and changing tables in numbered steps | Old data survives a change, and every computer gets the same tables |
| SeaweedFS + `boto3` | Photos, page pictures and print files | Free S3 server on the laptop. `boto3` is Amazon's own library, so real S3 should mostly need new settings. MinIO's free version is no longer maintained |
| Redis + Celery | Waiting jobs, and the workers that do them | Heavy work does not slow the API, and more workers can be added |
| Docker Compose | Starts every service with one command | The same versions on every computer |
| JSON logs + Prometheus metrics | Show what failed, what was slow and how often the AI was called | Standard tools. On AWS, CloudWatch could collect them |
| Pillow | Rotate, resize, read time taken | Simple image work |
| OpenCLIP `ViT-B-32`, `laion2b_s34b_b79k` | Embeddings for ceremony, repeats and search | Compares photos with words, no training needed |
| OpenCV | Sharpness, and runs YuNet and SFace | Fast and local |
| YuNet | Finds faces | Small, permissive licence |
| SFace | Turns a face into 128 numbers | Open licence, unlike InsightFace's ready-made models |
| scikit-learn DBSCAN | Groups matching faces | No need to know the number of people |
| PyTorch | Trains the small ceremony model | OpenCLIP already uses it |
| GPT-OSS 120B on Groq (`openai/gpt-oss-120b`) | Story plan and typed changes | Free plan, follows instructions well |
| Qwen 3.8 27B on Groq (`qwen/qwen3.8-27b`) | Looks at pages and scores them | Accepts images, free plan |
| LangGraph | Runs the art director loop | The loop has state, a branch and a stop rule |
| Gemini 3.5 Flash-Lite | Backup if Groq fails. The bigger 3.8 Flash was overloaded in all our tests | Free plan |
| Next.js + Tailwind CSS | Upload, album, chat, page templates | Reusable page designs |
| Playwright | Saves a page as an image | Print matches the screen |

Check the current model names and free limits in the Groq and Google consoles during phase 0. In December 2026, Groq's free plan was reported as 10 requests a minute and 100 a day for each model.

OpenCLIP should use the Mac's GPU (`mps`) when available, and the CPU otherwise. Docker cannot use the Mac's GPU, so for the video the worker runs directly on the Mac.

## Rules for each step

All numbers are in the config file. They were chosen on the 41 demo photos with `scripts/compare_demo.py`.

### 1. Clean photos

- Accept JPG and PNG. Skip anything else and report the reason.
- Reject a ZIP that is not valid, is too large once unpacked, or has file paths that leave the album folder.
- Fix rotation using EXIF. Make a copy 1024 px on the long side for the AI.
- Read the time taken. If it is missing, keep the file order and mark the time as unknown.
- Never change the original. The AI uses the small copy, and printing uses the original.

### 2. Embeddings

- Run photos in batches and normalise every embedding to length 1.
- Save them once per album in PostgreSQL. Steps 3 and 4 and the typed search reuse them.
- Never compare an OpenCLIP embedding with a face embedding. They have separate tables.

### 3. Ceremony

- Write 3 to 5 short descriptions for each ceremony and average their text embeddings.
- Compare each photo with every ceremony, and turn the results into scores that add up to 1.
- If the best score leads the second by less than 0.3, the photo is **unsure**.
- An unsure photo takes the ceremony of the nearest confident photo within 10 minutes.
- If the photo's own time is unknown, use the photos just before and after it in file order, but only if both are confident and agree.
- If neither rule gives an answer, mark it `needs_review` and let the user choose.
- Save where the answer came from: `clip`, `trained`, `time` or `user`. A user's choice always wins.

### 4. Repeats

- Two photos are repeats when similarity is at least 0.89, they were taken within 10 seconds, **and** both are tall or both are wide.
- If a time is unknown, require 0.95 and at most 3 places apart in file order.
- We do not use SHA-256 to find repeats. It finds only identical files, and embeddings already catch those.
- Keep the sharpest photo in the group. The others become spares, which swaps can use later. Never delete them.

### 5. People

- YuNet finds faces. Faces under 45 pixels on the small copy are protected from cropping but not compared.
- SFace makes 128 numbers per face, and DBSCAN with cosine distance groups them.
- Faces that match nobody stay ungrouped. This is normal for guests.
- The user names each group once, joins two groups by giving them the same name, or removes a wrong face.
- Wrongly joining two people is worse than splitting one person into two groups, so tune for that.

### 6. Story

- Send only text to the LLM, for example: `photo 3: haldi, bride + mother, sharp`.
- Ask for JSON: pages in order, the ceremony, one big photo and up to 3 small ones.
- Reject the plan if a photo does not exist, is a spare, is used twice, or a page has more than 4 photos.
- Ceremonies follow the time taken when it is known.
- On a bad plan, tell the LLM what was wrong and ask once more. If it fails again, build a simple plan in time order.

### 7. Layout

- No AI here. There are 19 templates and their mirror images, each with fixed photo places. The backend holds the places, and the frontend only draws them.
- Reject a template if any detected face is cut or sits on the fold.
- Score the rest by how well photo shapes fit, how big the main photo is, and how much empty space is left.
- If no template passes, use fewer photos on that page.

### 8. Art director

```
render page -> Qwen looks and scores -> good enough? -- yes --> keep best version
     ^                                       |
     |                                       no
     +---- code applies one allowed fix <----+
```

- Qwen sees one rendered page plus a short text list of the photos on it.
- It gives 0 to 2 points for each: strong main photo, balance and space, matching light and colour, important people clearly visible.
- Code gives the last 0 to 2 points, for photos that do not look alike, by comparing their embeddings. The total is out of 10.
- Code also tells Qwen how many photos are on the page, where they are and which ones look alike. In our first real run, Qwen counted 4 photos on a page with 2, because its server cuts a picture into pieces.
- It also picks **one** fix from the allowed actions and says why.
- Stop when the score is 8 or more, after 3 looks at the same page, or when a fix does not raise the score. For 8 pages, that is at most 24 requests.
- Always keep the best version, which may be the original.
- Save every score, reason and page image. The video and the tests need the before and after.

The score is the AI's own opinion, so it is not proof. Phase 6 checks it with real people.

### 9. Output

- One album page is a full 36 x 12 inch spread (width x height) with the fold in the middle.
- Print size is 10,800 x 3,600 px. In Playwright, use a 3600 x 1200 view at scale 3.
- The screen and the print use the same Next.js template.

### Typed changes

- The LLM gets the message, a short text version of the album and the allowed actions. It returns one action as JSON.
- Code finds photos by filtering on ceremony and people first, then ranking by similarity between the search words and the photo embeddings. pgvector does the ranking in SQL.
- Prefer photos not already used in the album.
- If nothing fits, change nothing and tell the user why.
- Each message has a `request_id`. The same ID returns the saved result and never applies the change twice.
- Each change saves a new album version. Undo goes back one version.

## Allowed actions

The chat and the art director use the same actions, applied by the same code.

| Action | Fields |
|---|---|
| `add_photos` | page, search, people, ceremony, count |
| `remove_photo` | page, photo_id |
| `swap_photo` | page, photo_id, and search or new_photo_id |
| `set_hero` | page, and photo_id or search and people |
| `make_bigger` | page, photo_id (moves to a template that gives it more room) |
| `simplify_page` | page |
| `no_action` | reason |

`apply_action(album, action, photos)` returns a new album. It must not read or write the database, so it is easy to test and can be reused if we deploy.

## Data formats

**Photo**

```json
{
  "id": 3,
  "file_name": "IMG_0003.jpg",
  "taken_at": "2026-02-10T10:42:00",
  "ceremony": "haldi",
  "ceremony_score": 0.88,
  "ceremony_source": "clip",
  "people": ["bride", "mother"],
  "sharpness": 212.4,
  "repeat_group": null,
  "is_spare": false
}
```

**Album**

```json
{
  "album_id": "a1",
  "version": 2,
  "style": "editorial",
  "pages": [
    {
      "page": 1,
      "ceremony": "haldi",
      "title": "Haldi",
      "template": "hero_left",
      "photos": [3, 2, 4]
    }
  ]
}
```

The first photo in `photos` is the big one.

**PostgreSQL tables:** `albums`, `photos`, `people`, `album_versions`, `page_reviews`, `ai_cache`, `chat_requests`, `photo_embeddings` (512 numbers each) and `face_embeddings` (128 numbers each).

- What we search or filter by gets its own column. The rest of a photo's details and each album version are stored as JSON.
- We compare with every photo of one album, which is exact and fast for a few hundred photos. A faster, approximate index (HNSW) only makes sense when searching across very many photos.

## Where things are saved

| What | On the Mac | If deployed (phase 8) |
|---|---|---|
| Original photos and print pages | S3 (SeaweedFS) | Not online |
| Small copies | S3 (SeaweedFS) | Web copies on Vercel, in the Next.js `public` folder |
| Photo details and album | PostgreSQL | `photos.json` and `album.json` on Vercel and Render |
| Embeddings | PostgreSQL, with pgvector | Copied to Render for search |
| Changes | PostgreSQL | The visitor's own browser |
| Waiting jobs | Redis | Not needed |

PostgreSQL stores the details of each photo, not the photo itself. We use no paid cloud storage.

**On AWS, the same parts would be:** RDS for PostgreSQL, S3 for SeaweedFS, ElastiCache for Redis, containers for the API and workers, and CloudWatch for logs and metrics. We have not run it there.

## API

| Endpoint | Work |
|---|---|
| `POST /albums` | Upload a ZIP. Answers at once with an ID and works in the background |
| `GET /albums/{id}/status` | Current step and any problem |
| `GET /albums/{id}/photos` | Photos with their details |
| `GET /albums/{id}/photos/{photo_id}/image` | Small copy of one photo |
| `PATCH /albums/{id}/photos/{photo_id}` | Correct the ceremony |
| `POST /albums/{id}/rerun` | Try a failed album again, or repeat the work from one step |
| `GET /albums/{id}/people` | Groups of faces, the biggest first |
| `PATCH /albums/{id}/people/{person_id}` | Name a group. Two groups with the same name are joined |
| `DELETE /albums/{id}/people/{person_id}/faces/{photo_id}/{face}` | Remove a wrong face |
| `POST /albums/{id}/build` | Plan and lay out the album |
| `POST /albums/{id}/review` | Run the art director |
| `GET /albums/{id}/reviews` | What the art director saw: scores, reasons and pictures |
| `GET /albums/{id}` | Latest album |
| `POST /albums/{id}/chat` | Typed change |
| `POST /albums/{id}/undo` | Go back one version |
| `POST /albums/{id}/change` | A change made by clicking a photo. The same actions as typing, but no AI is needed |
| `GET /sample`, `POST /sample` | The sample wedding, with its credit. It works only if `data/demo.zip` is there |
| `POST /albums/{id}/print` | Make the print JPGs |
| `GET /albums/{id}/print` | Download the print JPGs as a ZIP |
| `GET /albums/{id}/print/soft-photos` | Photos too small to be sharp in print |

## When something fails

| Problem | What happens |
|---|---|
| Bad file in the ZIP | Skip it and say why |
| Groq limit or error | Wait and retry, then use Gemini |
| Both AIs fail | Keep the last good album and show a clear message |
| Bad AI answer | Reject it, ask once more, then use the simple fallback |
| Same request sent twice | Return the first result |
| Two requests start the same job together | One database update decides, so only one starts |
| A worker stops in the middle of a job | The job is given out again and continues from the last finished step |

Save every AI answer in `ai_cache`, using the model, prompt and input as the key, so repeated runs do not use up the free limit.

## Decisions and reasons

| Decision | Reason |
|---|---|
| No LangChain | Simple LLM calls need only the provider's own library |
| LangGraph only for the art director | It is the only part with a real loop |
| PostgreSQL and not SQLite | The API and the workers are separate programs that write at the same time |
| pgvector and not a separate vector database | One database to run, and photo details and embeddings can be used in one query. For a single album NumPy was enough, and `v1-laptop` shows that |
| Celery workers and not threads in the API | Heavy work does not slow down the API, and a restart of the API does not stop it |
| Two queues | The art director mostly waits for the online AI, so a new upload should not wait for it |
| No Kubernetes | Docker Compose is enough for one computer |
| No MongoDB | PostgreSQL stores JSON as well |
| No login yet | It is out of scope for the demo. A real product needs it, because anyone who can reach the API can see every album |
| Not called RAG | We find photos by meaning, but no LLM writes an answer from them. The right name is semantic search |
| Not called fine-tuning | We train a small model on top of OpenCLIP and do not change OpenCLIP. The right name is transfer learning |
| Album versions in PostgreSQL | Undo needs the older versions. If we deploy to a free server that loses files, the browser will hold the album |
