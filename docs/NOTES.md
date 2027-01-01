# Notes

How each part works, why it was built this way and where it fails.

## Phase 0: Setup

### Two programs
- **What:** Next.js shows the screens. FastAPI does the photo and AI work.
- **Why this:** the AI tools are in Python, and Next.js suits polished page designs. One Python program with simple HTML pages would be less work, but harder to make look premium.
- **How:** the browser only talks to Next.js. Anything under `/api` is passed on to FastAPI.
- **Where it fails:** Next.js cuts passed-on uploads at 10 MB by default. Our first real ZIP was 17 MB and failed, so the limit is now 500 MB. Next.js holds the upload in memory, which is fine for one user but not for many.

### Storage module
- **What:** the only code that reads and writes photo files.
- **Why this:** originals are protected in one place. It also made moving from a folder to S3 much easier, see phase 9.
- **How:** an original is saved with the condition "only if there is nothing with this name yet". The S3 server checks it, so an original cannot be overwritten, even by two workers at the same moment.
- **Where it fails:** every photo goes through our API on its way to the browser. With many users, S3 should send it directly, through a link that works for a short time.

## Phase 1: Understand the photos

### Pipeline runner
- **What:** runs clean, embed, ceremony and repeats in order.
- **Why this:** plain Python is enough for steps that always run in the same order. We did not use LangChain.
- **How:** each finished step is saved in PostgreSQL. A stopped album continues from the first step that is not done. Who runs it, and when, is decided by the queue, see phase 9.
- **Where it fails:** each worker does one album at a time. More albums at once need more workers.

### Embeddings
- **What:** OpenCLIP turns each photo into 512 numbers. Photos with similar content get similar numbers.
- **Why this:** it was trained on photos with their captions, so photos and words can be compared with no training of our own.
- **How:** every list of numbers is scaled to length 1. Cosine similarity is then just multiplying two lists and adding up the result.
- **Where it fails:** it sees the whole scene. It does not know who a person is.

### Ceremony
- **What:** compares each photo with 3 to 5 written descriptions of each ceremony. This is zero-shot classification.
- **Why this:** we have no labelled photos to train on yet.
- **How:** if the best score does not lead the second by 0.3, the photo is unsure and takes the ceremony of a confident photo taken within 10 minutes.
- **Where it fails:** it can be confident and wrong, and then the time rule does not help. With the first descriptions, most wrong photos were called bidaai, because its descriptions mostly said "a bride".

### Repeats
- **What:** finds almost identical photos and keeps the sharpest.
- **Why this:** similarity alone would remove the same pose taken 20 minutes later. Time alone would remove two different photos taken seconds apart.
- **How:** two photos are repeats when similarity is at least 0.89, they are at most 10 seconds apart and both are tall or both are wide. Sharpness is how strongly brightness changes between neighbouring pixels.
- **Where it fails:** when something large moves between two shots. Photos 37 and 38 are one second apart, but a cloth now covers the bride's face, and similarity drops to 0.86.

## Phase 2: First album

### Story planner
- **What:** the LLM decides which photos go together, in what order, and writes short titles.
- **Why this:** choosing a story is a judgement, which an LLM does well. It gets only text, such as `photo 3: haldi, 13:25, 2 faces, tall, sharp`, so no photo leaves the Mac.
- **How:** Pydantic checks the shape of the answer. Then our rules check it: every photo exists, is not a spare, is used once, fits the page's ceremony, and there are at most 4 on a page. A bad plan is sent back once with the reasons. After a second bad plan, plain code makes a simple plan in time order.
- **Where it fails:** it cannot see the photos, so it may put two similar poses on one page.

### Layout engine
- **What:** chooses a template and decides how each photo is cropped.
- **Why this:** cutting a face is never acceptable, and code can guarantee that rule for every face it knows about. An AI cannot.
- **How:** each template is a list of places in inches on a 36 x 12 page. Code tries every template with the right number of photos, moves each crop so all faces stay inside, and refuses it if a face is cut or on the fold. The rest get a score for fit, size of the big photo and empty space. If nothing passes, it uses fewer photos.
- **Where it fails:** it protects only the faces YuNet finds. A face turned away or covered can still be cropped.

### AI client
- **What:** the only code that talks to an online AI.
- **How:** it asks Groq, then Gemini if Groq fails. Good answers are saved with a key made from the model, the prompt and the question, so the same question is asked online only once.

## Phase 4: Art director

- **What:** looks at a picture of the finished page, gives it 0 to 10 points, picks one fix and looks again.
- **Why this:** a page can follow every rule and still look weak. Only something that sees the page can notice.
- **How:** LangGraph runs a loop of two steps, look and fix. It stops at 8 points, after 3 looks, when a fix does not raise the score, or when a fix is refused. The best version is kept, which may be the original. The fix goes through the same code as a typed change, so the AI cannot break the layout.
- **Why it is an agent:** it acts, sees the result of its action and decides what to do next.
- **Who answers what:** Qwen answers four questions, about what only eyes can judge. Code answers the fifth, whether photos look alike, because it can compare their embeddings.
- **Where it failed, and the fix:** in the first real run, Qwen said a page had "three close-up photos" when it had two. Its server cuts a picture into pieces and also shows it whole, so photos were counted twice. It also removed an almost identical photo and then gave both versions 6 points, so the worse one stayed. Now code states the facts and scores the likeness.
- **Where it fails:** the score is the AI's own opinion. It is not proof that a page is better. We checked that it notices clearly bad pages: on 3 pages, cutting the faces out of the big photo and shrinking the others lowered Qwen's score from 5, 7 and 4 to 2, 1 and 1 out of 8. That does not show that it can judge small differences.
- **Free limits:** Groq allows 100 requests and 200,000 tokens a day for this model, and 8,000 tokens a minute. One review of an album needs 8 to 24 requests and takes about 5 minutes. When a limit is reached, Gemini takes over by itself. We saw this happen: it answered in about 3 seconds a page.
- **No guessed relations:** one real note said "the bride and her mother", which nobody had told it. Now the prompt forbids it, and code drops any sentence with such a word, unless the user used that word as a name.
- **Its own worker:** the art director mostly waits for the online AI. It runs beside the main worker, so a new upload does not have to wait 5 minutes.
- **Undo:** its notes belong to the album version it made. If that version is undone, they go away too.

## Phase 5: Change by typing

- **What:** a message in any language becomes one allowed action. This is the idea behind tool calling.
- **How:** the LLM fills in the action. Code finds the photos, checks the result and saves a new version. Undo removes the newest version.
- **Search:** the words become 512 numbers with OpenCLIP and are compared with the photos. This is semantic search. It is not RAG, because no LLM writes an answer from what was found.
- **Double clicks:** each message has a request ID. The answer and the new version are saved together, so the same ID can never change the album twice. This is called idempotency.
- **Where it failed, and the fix:**
  - "sacred fire" did not find the fire photos. Searching for "a wedding photo of sacred fire" put them first and second.
  - When the right photos were already used, the next best one was added and the app said "Done". Now it says which page they are on.

## Settings chosen on the demo photos

Measured with `scripts/compare_demo.py` on the 41 demo photos. These photos were used to choose the settings, so this is **not** the accuracy of the app.

| What | Before | After | What changed |
|---|---|---|---|
| Correct ceremony, with the time rule | 27 of 41 | 40 of 41 | Descriptions that say what is special about each ceremony, instead of "a bride" in most of them. Unsure margin from 0.15 to 0.3 |
| Repeat pairs found | 5 of 15 | 12 of 15 | Similarity from 0.95 to 0.89. A tall and a wide shot no longer count as repeats |

The one wrong photo is number 5, a haldi portrait from the side. The app is confident that it is shaadi, so the time rule does not step in.

## Phase 7: Print files

- **What:** one JPG for each page, 10,800 x 3,600 dots, which is 36 x 12 inches at 300 dots an inch.
- **Why this:** a hidden browser opens the same page the user sees and saves a picture of it. A second drawing program could look different from the screen.
- **How:** the page is 3,600 wide with 3 real dots for every screen dot, and it loads the original photos instead of the small copies. The ZIP is named after the content of the pages, so an old print is never given out after a change.
- **What we saw:** 9 pages took 9 seconds on the MacBook Air. Shrunk to screen size, they differ from the screen by 1.5 to 3.1 out of 255, because the originals are sharper than the small copies.
- **Where it fails:** the colours are for screens (RGB). A print shop may need CMYK and extra space at the edges for cutting, which we do not add.

## Phase 3: Know the people

- **What:** finds which faces belong to the same person. The user names each group once, such as Bride or Mother. The names go into the story plan and into typed changes.
- **Why this:** SFace is small, free and runs on the Mac. DBSCAN finds the number of people by itself. K-means needs that number first, and it forces every guest into a group.
- **How:**
  - SFace turns each face of at least 45 pixels into 128 numbers. Two faces are close when their cosine distance is at most 0.45.
  - DBSCAN joins faces through chains: A is close to B, and B is close to C, so all three are one person. A face close to nobody stays alone.
  - Two groups with the same name become one. This is how the user joins a person who was split.
- **Why face numbers and photo numbers are never mixed:** OpenCLIP describes the scene and SFace describes the face. They come from different models, so comparing them means nothing. They are saved in separate tables.
- **What we saw on the 41 demo photos:** 84 faces were large enough. DBSCAN made 10 groups and left 21 faces alone. The bride's group has 36 faces, in both her yellow haldi clothes and her red wedding clothes.
  - Two photos of the bride score 0.47 in the middle, and as low as 0.12 when she turns away. The bride and others score 0.18 in the middle. The low pairs are still joined, because of the chains.
- **Where it fails:**
  - Photo 5 shows the bride from the side, and it was left out of her group.
  - One small group of women with glasses may hold two different people. I could not tell by eye.
  - Chains can also join two people. At a distance of 0.6, most faces became one big group.
- **Privacy:** faces never leave the Mac. The names do go to the online AI as text, so the screen suggests roles instead of real names.

## The screens

- **What:** the look follows FotoOwl's website: cream background, gold for the main action only, Inter Tight headlines, rounded cards and pill buttons. The album pages keep their own magazine style, because they are the printed product.
- **Why this:** the demo should feel like a natural next step after FotoOwl's gallery. We use no FotoOwl logo, and every page says it is an independent demo.
- **How we removed steps:**
  - Drop loose photos or a ZIP. Loose photos are packed into a ZIP, so the backend still has one way in.
  - The album opens by itself. Checking ceremonies and naming people are optional and can be done later.
  - Click a photo to make it bigger, swap it or remove it. This uses the same checked actions as typing, so it works even when the online AI is down.
  - Long work shows which page it is on.
- **Bug we found by clicking through the app:** Next.js keeps earlier screens in memory. Going back to Photos jumped straight to the album again, because an old "making the album" note was still set.
- **Where it fails:** the pages are 3 times as wide as they are high, so photos look small on a phone.

## Scenario testing

- **What:** we tried the app like a real user: 20 kinds of uploads, more than 30 backend requests and 9 browser scenarios, with stand-in AI answers.
- **What held:** no wrong AI answer ever changed the album, and five double clicks made one change.
- **What we fixed:** a refresh during long work showed an empty page, uploads waited for the art director, the home page did not list your albums, updating the album replaced your page changes without a warning, some errors were hidden or did not help, and a typed change could be lost when the album was rebuilt at the same moment.
- **How a lost change is prevented:** a change is saved only if the album is still the version it was made from. If not, the app says so and asks you to try again. This is called optimistic locking.
- **Still open:** no HEIC photos, no way to delete an album, and on a phone the album is small and does not react to a swipe.

## Phase 6: Accuracy

- **What:** 151 labelled photos from 108 weddings, none used to choose a setting. The app was right on 126 (83%).
- **Why new photos:** the demo photos helped us choose the settings. A test on them only shows that we chose well for them.
- **Precision and recall, with haldi:** recall is how many of the haldi photos were found: 22 of 43. Precision is how often "haldi" was right when the app said it: 22 of 23. So the app rarely says haldi wrongly, but it misses half of them.
- **Transfer learning:** we kept OpenCLIP as it is, and trained only a small model (logistic regression) on its 512 numbers. It got 124 of 151 (82%). It found more haldi (31) but fewer shaadi (65), so it was not better, and we do not use it.
- **Why whole weddings are kept apart:** photos of one wedding have the same people, clothes and light. If some were used for training and others for testing, the model could recognise the wedding and not the ceremony, and the result would look too good.
- **Why a range:** we picked weddings at random again and again and measured each time. The result is probably between 76% and 90% for other weddings, so 83% against 82% is no real difference.
- **Where it fails:**
  - 16 haldi photos were called shaadi. 10 of them are gaye holud, the haldi of Bengal and Bangladesh. In most of the 16, hardly any turmeric can be seen.
  - The app was sure about 21 of its 25 mistakes, so "Please check" does not catch most of them.
  - Reception and bidaai are not tested: we found 0 and 2 photos.
  - One person made the labels and could read the titles, and many mehndi photos are close-ups of hands, which are easy.
- **What we did not do:** change the descriptions after seeing these mistakes. Then this would no longer be a fair test. That needs new photos.

## Phase 9: Production setup

The first version used SQLite, files and threads inside the API. It was right for one user on one laptop, and it is saved as `v1-laptop`. This version does the same work with tools that can serve many users. We have run it on one laptop only.

### PostgreSQL
- **What:** holds everything except the photo files: albums, versions, people, reviews and saved AI answers.
- **Why this:** the API and the workers are separate programs that write at the same time, and later they may run on different computers. SQLite is one file on one computer and lets one program write at a time.
- **How:** SQLAlchemy writes the SQL. Album state has its own columns, because we filter by it. Photo details and album versions are JSON, because we always read them whole.
- **Changing tables:** Alembic keeps every change as a numbered file in Git. Every computer runs the same files in the same order, so a table never has to be changed by hand.
- **Where it fails:** we have no backups. On AWS, RDS can make them.

### pgvector
- **What:** lets PostgreSQL store lists of numbers and sort by how alike they are.
- **Why this:** the embeddings sit next to the photo details, so there is no second database to run and keep in step.
- **How:** "sacred fire" becomes 512 numbers. One SQL query compares them with every photo of the album and sorts by cosine distance.
- **Exact or approximate:** we compare with every photo, so the answer is exact. With millions of photos that is slow. An index called HNSW then looks at only a small part of them. It is much faster, but it can miss a photo.
- **What we saw:** the same order as NumPy on the 41 demo photos. For one album it is not better than NumPy. It matters when searching across many albums.

### S3 storage
- **What:** photos, page pictures and print files are in S3, which stores files by name over the network.
- **Why this:** every server sees the same photos, and a server can be replaced without losing any.
- **How:** on the laptop, SeaweedFS plays the part of S3. We use `boto3`, Amazon's own library, so moving to AWS should mostly mean new settings. We have not tried it there.
- **What it costs:** sorting the 41 photos takes 6.0 seconds, and took 4.7 with plain files. Our logs showed why: saving photos one after another took too long. Now 8 files are sent at the same time.
- **Why not MinIO:** it used to be the usual choice, but its free version is no longer maintained.

### Queue and workers
- **What:** the API only writes down the job and answers at once. Celery workers do the work.
- **Why this:** photo analysis needs a lot of memory and time. Outside the API, it cannot slow down the screens, and we can add workers without changing code.
- **How:** Redis holds the waiting jobs. A message holds only the album's ID, because what to do next is in PostgreSQL. There are two queues, so an upload does not wait for the art director.
- **When a worker stops:** a job leaves the queue only when it is finished. A new worker also looks for unfinished albums when it starts. So a job can arrive twice, and that must be harmless: a lock in PostgreSQL lets one worker at a time touch an album, and a finished album is left alone.
- **What we saw:** we killed a worker in step 2 of 6, and a new one finished the album. An upload was sorted in 9 seconds while the art director was working.
- **Where it fails:** each worker does one job at a time, so many uploads at once still wait in line.

### Starting a job only once
- **The problem:** before, the code first asked "is it running?" and then wrote "running". Two requests at the same moment could both hear "no". This is called a race condition.
- **The fix:** one SQL statement does both: set it to running, where it is not running yet. PostgreSQL lets only one of them change the row.
- **What we saw:** 20 requests at the same moment gave 1 start, 19 refusals and 1 album version.

### Logs, metrics and health
- **What:** logs tell the story of one album. Metrics are numbers over time, such as how many requests failed. The health check says whether the app can reach the database, the queue and the photos.
- **How:** each log line is JSON and carries the album's ID and the request's ID. `/metrics` is in the format that Prometheus reads.
- **What is never logged:** keys, photos, names and messages. For an error we write its kind and place, but not its text, because the text could hold such details.
- **Where it fails:** nothing collects the metrics yet, and nobody is warned when something breaks. That would be Prometheus with Grafana, or CloudWatch on AWS.

### Docker
- **What:** packs a program with everything it needs, so it runs the same on every computer. Compose starts all the parts in the right order.
- **How:** the API and both workers use the same image and differ only in the command that starts them.
- **What it showed us:** everything worked on the Mac, but not in the first Linux container. PyTorch and torchvision came from two different builds, so OpenCLIP did not load. Now both come from the same place, and a test checks it.
- **Where it fails:** Docker cannot use the Mac's graphics chip. Sorting the 41 photos took 8 seconds instead of 6, so for the video the workers run directly on the Mac.

### What is still missing for a real product
Login and an owner for each album, limits for each user, backups, alarms, and a test with many users at once.
