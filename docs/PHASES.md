# Phases

Each phase solves one part of the problem and ends with something that works. Do them in order, one at a time.

**Active phase: 7, the video.** Everything in phases 0 to 7 and 9 is built. The unticked tasks need a person: a look at the design, new photos, or the video.

| Phase | Problem it solves | Status |
|---|---|---|
| 0. Setup | Nothing runs yet | [x] |
| 1. Understand photos | The app has photos but does not know what is in them | [ ] |
| 2. First album | Sorted photos are still not an album | [ ] |
| 3. Know the people | The app does not know who the mother is | [x] |
| 4. Art director | Some pages look weak | [ ] |
| 5. Change by typing | The family wants changes | [x] |
| 6. Prove it | "It works well" is not proof | [ ] |
| 7. Print and video | Nobody outside this laptop has seen it | [ ] |
| 8. Deploy (optional) | People cannot try it themselves | [ ] |
| 9. Production setup | It works for one user on one laptop, but could not grow | [x] |

**If time is short:** phases 0, 1, 2, 4 and 5, plus the video from phase 7.

**How to use this file:** build the tasks in order. After each task, run its check before starting the next one. Tick a task only when its check passes.

---

## Phase 0: Setup

**Big problem:** we need a frontend, a backend and five AI models working on one Mac.

| Smaller problem | Solution |
|---|---|
| Two programs must talk | Next.js calls FastAPI |
| Keys and photos could leak | `.env` and `data/` stay out of Git |
| Settings get scattered | One config file |
| AI models may not load | One check script tests each of them |

**Tasks**
- [x] 0.1 Create the folders from `docs/ARCHITECTURE.md`, `.gitignore` and `.env.example`. *Check: `git status` shows no photos, keys or model files.*
- [x] 0.2 Start FastAPI and Next.js. *Check: the web page shows "Backend connected".*
- [x] 0.3 Create the config file for models, prompts and thresholds, and the storage module. *Check: a test saves a small image and reads it back.*
- [x] 0.4 Download the YuNet and SFace files with a script. *Check: a test photo gives at least one face.*
- [x] 0.5 Write the AI check script. *Check: it passes for OpenCLIP, YuNet, SFace, GPT-OSS and Qwen, and prints the current free limits if they can be read.* (Gemini's bigger model was overloaded, so the backup is now 3.5 Flash-Lite.)
- [x] 0.6 Write the script that puts times into the demo photos from `docs/demo_photos.csv`. *Check: a photo shows the right time, and a blank time stays blank.*
- [x] 0.7 Fill in the commands section of `CLAUDE.md`. *Check: following it from the start works.*

---

## Phase 1: Understand the photos

**Big problem:** a ZIP is only a pile of files. The app must find out what each photo shows.

| Smaller problem | Solution | Type |
|---|---|---|
| Files may be broken, sideways or huge | Check, turn upright, make a small copy | Code |
| A computer cannot compare scenes | Turn each photo into 512 numbers | AI |
| Which ceremony is it? | Compare the photo's numbers with descriptions | AI |
| Some photos give no clue | Use photos taken around the same time | Code |
| Many photos are almost the same | Similar numbers and close in time | Code |

**Tasks**
- [x] 1.1 Upload, request checks and cleaning. *Check: a ZIP with one PDF inside keeps the photos and reports the PDF as skipped.*
- [x] 1.2 Pipeline runner with progress and saved results. *Check: stop the app halfway, restart, and it continues from the last finished step.*
- [x] 1.3 Embeddings. *Check: photos 1 and 2 score higher with each other than with photo 34. A second run does not calculate them again.*
- [x] 1.4 Ceremony detection without the time rule. *Check: show the top two scores for every demo photo.*
- [x] 1.5 Time rule for unsure photos. *Check: every unsure photo taken near confident ones gets their ceremony, and its source says `time`.*
- [x] 1.6 Repeats. *Check: photos 1 and 2 are repeats. Photos 17 and 18, a similar scene 7 seconds apart, are not repeats of each other.*
- [x] 1.7 Results screen: photos grouped by ceremony, unsure ones marked, spares shown under the kept photo, and a way to correct the ceremony. *Check: a correction stays after a re-run.*
- [ ] 1.8 Compare with `docs/demo_photos.csv` and print what was wrong. *Check: the thresholds are chosen from these results and my first 6 phone photos, and written in the config.*

**Tests:** missing time, unsure photo with and without a confident neighbour, similar but far apart in time, close in time but different, three repeats in a row, bad ZIP.

---

## Phase 2: First album

**Big problem:** sorted photos are not a story, and a page can easily look crowded or cut someone's face.

| Smaller problem | Solution | Type |
|---|---|---|
| Which photos go together, in what order? | The LLM reads photo details and suggests a plan | AI |
| The LLM can make mistakes | Pydantic and rules check the plan | Code |
| Groq may be down or at its limit | Wait, retry, use Gemini, then a simple plan in time order | Code |
| Faces can be cut or land on the fold | Find faces, and reject templates that harm them | AI + code |
| It must look premium | A few carefully designed templates | Design |

**Tasks**
- [x] 2.1 AI client with retry, Gemini backup and answer cache. *Check: the same question twice makes one online request.*
- [x] 2.2 Story planner. *Check: the demo photos give a plan that starts with haldi and ends with shaadi.*
- [x] 2.3 Plan checks and fallback. *Check: a made-up plan with photo 99 is rejected, and two bad plans lead to the simple plan.*
- [x] 2.4 Find faces with YuNet and save their positions. *Check: boxes drawn on 5 photos are on the faces.*
- [ ] 2.5 Design 2 Editorial templates first and show them to me. *Check: I approve the look before the other 4 are made.*
- [x] 2.6 Layout engine. *Check: no face is cut or on the fold on any demo page.*
- [x] 2.7 Page-turning album on the screen. *Check: every page opens, and it looks right on the laptop.*

**Note:** names come in phase 3. Until then, the LLM gets the number of faces and not who they are.

**Tests:** photo used twice, spare used, 5 photos on a page, photo with no faces, all templates rejected.

---

## Phase 3: Know the people

**Big problem:** the app sees faces but does not know that two faces are the same person.

| Smaller problem | Solution | Type |
|---|---|---|
| Compare faces | Turn each face into 128 numbers | AI |
| We do not know how many people there are | DBSCAN finds the groups by itself | Code |
| The app cannot know names | The user names each group once | You |
| Groups can be wrong | Merge groups or remove a face | You |

**Tasks**
- [x] 3.1 Face numbers with SFace. *Check: photos of the bride score higher with each other than with other people.*
- [x] 3.2 Group faces with DBSCAN. *Check: show every group, and list any that mix two people.*
- [x] 3.3 People screen: name, merge and remove. *Check: naming one group "mother" adds her to all its photos.*
- [x] 3.4 Use names in the story plan. *Check: the text sent to the LLM contains names.*

**Tests:** face that matches nobody, merge keeps all photos, names stay after a re-run.

---

## Phase 4: AI art director

**Big problem:** a page can follow every rule and still look weak.

| Smaller problem | Solution | Type |
|---|---|---|
| The AI cannot see a web page | Playwright takes a picture of it | Code |
| "Looks good" is vague | Five fixed questions, 0 to 2 points each | AI |
| The AI could break the design | It picks one fix from the allowed list | AI + code |
| A fix can make it worse | Keep the best version | Code |
| It could go on forever | Stop at 8 points, after 3 looks, or when a fix does not help | Code |

**Tasks**
- [x] 4.1 `apply_action` for all allowed actions. *Check: tests cover every action, and the original album is never changed.*
- [x] 4.2 Page picture. *Check: the picture matches the screen.*
- [x] 4.3 Qwen scores one page. *Check: a page made badly on purpose scores lower than a good one.* (3 pages, each also made badly: 5, 7 and 4 points against 2, 1 and 1, out of 8. The bad pages were very bad, so this does not show that Qwen sees small differences.)
- [x] 4.4 LangGraph loop with the stop rules. *Check: it always stops within 3 looks, also when Qwen gives a bad answer.*
- [x] 4.5 Run it on all pages and save the page reviews. *Check: every look has a score, a reason and a picture.* (8 pages: 14 looks in 338 seconds. Most of that is waiting for the free token limit.)
- [ ] 4.6 Before and after view. *Check: at least one page is clearly better to my eye.*

**Tests:** worse page is thrown away, repeated fix is refused, Qwen fails and the original page stays.

---

## Phase 5: Change by typing

**Big problem:** people ask for the same thing in many ways and languages.

| Smaller problem | Solution | Type |
|---|---|---|
| Understand the message | The LLM turns it into one allowed action | AI |
| Find "an emotional photo" with no such tag | Compare the words with the photo embeddings | AI |
| Impossible requests | Change nothing and explain | Code |
| Double clicks | A `request_id` for each message | Code |
| People change their mind | Save versions, and allow undo | Code |

**Tasks**
- [x] 5.1 Search by meaning. *Check: "sacred fire" returns photo 33 or 34 near the top.*
- [x] 5.2 Message to action. *Check: 10 sample messages give the right action, including one in Marathi. Run `scripts/check_messages.py`.* (20 of 20 were right. We improved the wording while testing on these same messages, so this is a check and not an accuracy number.)
- [x] 5.3 Chat box that updates only the changed page. *Check: "Add a photo of the sacred fire" works.* (Tried in the browser with the real AI: it added photo 34.)
- [x] 5.4 Request IDs, versions and undo. *Check: the same request sent twice makes one change, and undo brings the old page back.*

**Try these messages:** "Make the photo of the laughing women the big one in haldi", "Haldi che ajun photo taka", "This page is too crowded", "Add a photo from the reception" (there is none, so nothing should change).

---

## Phase 6: Prove it

**Big problem:** we picked the demo photos ourselves and used them to choose the thresholds, so doing well on them proves little.

| Smaller problem | Solution |
|---|---|
| Demo photos were used to choose the thresholds | Test on other real photos (see `docs/DATA.md`) |
| OpenCLIP was not made for Indian ceremonies | Train a small model on top of it |
| Photos from one wedding look alike | Test on weddings not used in training |
| The art director judges its own work | Ask people to choose, without telling them which is new |

**Tasks**
- [x] 6.1 Collect and label the real photos, with `credits.csv`. *Check: every photo has a label, licence and `wedding_id`.* (151 photos from 108 weddings, in `docs/ceremony_photos.csv`. A second person still has to check the labels.)
- [x] 6.2 Measure ceremony detection without training, with the time rule off. *Check: one command prints the results.* (126 of 151.)
- [x] 6.3 Train the small model and compare on the same test photos. *Check: use it only if it is better.* (124 of 151, so it is not used.)
- [ ] 6.4 Measure repeats on new phone photos and faces on friends' photos. *Check: the first 6 phone photos are left out, because we used them to choose the thresholds.*
- [x] 6.5 Test 20 typed messages against the correct action. (20 of 20, but the wording was improved on these messages, so it is not an accuracy number.)
- [ ] 6.6 Art director test: show at least 5 people the before and after pages in mixed order. *Check: count which one they prefer.*
- [ ] 6.7 Results page. *Check: every number shows how many photos, pages or people are behind it.*

---

## Phase 7: Print and video

**Big problem:** a viewer must understand the project in 2 minutes.

**Tasks**
- [x] 7.1 Print JPGs at 10,800 x 3,600 px. *Check: they match the screen. Note in the README if any demo photo is too small to be sharp at full print size.*
- [ ] 7.2 README: problem, diagram, how to run, results, weaknesses. *Check: someone else can follow it.*
- [x] 7.3 Check the repository and its history for photos and keys. *Check: none are found.*
- [ ] 7.4 Record the video using the video plan. *Check: it says the demo photos are open-licence photos of one real wedding, and credits them.*

---

## Phase 8: Deploy (optional)

Only after the video is finished. Use only free plans that need no credit card. If a service asks for a card, stop and tell me.

**Big problem:** free servers are small, sleep when idle and lose saved files.

| Smaller problem | Solution |
|---|---|
| Photo AI is too big for a free server | Process the sample album on the Mac. No uploads on the live link |
| Photos need a place online | Small web copies in the Next.js `public` folder, on Vercel |
| The server loses its files | The visitor's browser keeps their changes |
| Search needs OpenCLIP's text half | Put only that part on Render, compressed. Test that it fits in 512 MB |
| The server sleeps | The album opens from Vercel while the chat wakes up |
| Visitors could use up the free AI limit | About 10 changes for each visitor |

**Tasks**
- [ ] 8.1 Export the sample album: web copies, `photos.json`, `album.json` and embeddings.
- [ ] 8.2 Make the chat work without a database, by sending the album with each message.
- [ ] 8.3 Test the compressed text model's memory use on the Mac first. *Check: the whole backend stays under 512 MB. If not, deploy the album without chat.*
- [ ] 8.4 Deploy with the Vercel command line, so the photos do not go into Git, and put FastAPI on Render.
- [ ] 8.5 Say on the page that it is a sample album with open-licence photos, and credit each one with its author, licence and link.

---

## Phase 9: Production setup

Done before phase 8. The screens and the AI steps stay the same. Login, request limits, Kubernetes, MongoDB and real AWS are left out.

**Big problem:** SQLite, files on one disk and threads inside the API work for one user on one laptop. They do not work with more servers.

| Smaller problem | Solution |
|---|---|
| Only one computer can use the SQLite file | PostgreSQL |
| Changing a table could break old data | Alembic migrations |
| Embeddings are in files, one per album | pgvector, in the same database |
| A second server cannot see the photos | S3 storage, with SeaweedFS on the laptop |
| Heavy work shares the API's process | Redis queue and Celery workers |
| Two requests at the same moment can start a job twice | One atomic database update |
| It is hard to see what failed or was slow | JSON logs, metrics and a health check |
| Every computer is set up by hand | Docker Compose |

**Tasks**
- [x] 9.1 Save the version before the move as the Git tag `v1-laptop`. *Check: the tag is on GitHub.*
- [x] 9.2 Start PostgreSQL, Redis and SeaweedFS with Docker Compose. *Check: one command starts all three, and each reports that it is healthy.*
- [x] 9.3 Move all tables to PostgreSQL, with Alembic. *Check: all tests pass on a real PostgreSQL, here and on GitHub, and an empty database gets all its tables with one command.*
- [x] 9.4 Move photo and face embeddings to pgvector. *Check: "sacred fire" finds the same photos as before.* (41 demo photos: the same order as NumPy. Photos 33 and 34 come first.)
- [x] 9.5 Move photo files to S3. *Check: an album works from upload to print, and an original can still not be overwritten.* (Upload to print in the real app. S3 itself refuses to overwrite an original.)
- [x] 9.6 Move the work to Celery, with one queue for photos and one for the art director. *Check: an upload finishes while the art director works, and a stopped worker's job continues.* (Upload: 9 seconds while the art director worked. A worker was killed in step 2, and a new one finished the album.)
- [x] 9.7 Start each job with one atomic update. *Check: 20 requests at the same moment start one job.* (20 requests: 1 accepted, 19 refused, 1 album version.)
- [x] 9.8 Add JSON logs, `/metrics` and a health check for each service. *Check: one album can be followed through the logs by its ID, and no key or photo is in them.*
- [x] 9.9 Put the API, worker and website in Docker too. *Check: `docker compose up` on a clean copy makes the sample album.* (A new copy from GitHub: 41 photos sorted in 8 seconds, then the album and the print files. The AI model was copied in, because its 600 MB download was slow.)
- [x] 9.10 Compare with `v1-laptop`. *Check: all scenario tests pass, ceremony detection is still 126 of 151, and the times of both versions are written down.* (All pass, and it is still 126 of 151. Sorting 41 photos: 4.7 seconds before, 6.0 now, without the first start.)
- [x] 9.11 Update the README, `docs/NOTES.md` and the video script. *Check: they describe only what is built.*

**Tests:** they use a real PostgreSQL, Redis and S3 server, and still never call Groq or Gemini.
