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
- **Why this:** originals are protected in one place, and moving to cloud storage would change one file.
- **How:** an original is written to a temporary file and then linked into place. Linking fails if the original already exists, so it cannot be overwritten.
- **Where it fails:** it works on one computer only.

## Phase 1: Understand the photos

### Pipeline runner
- **What:** runs clean, embed, ceremony and repeats in order.
- **Why this:** plain Python is enough for steps that always run in the same order. We did not use LangChain or a job queue.
- **How:** each finished step is saved in SQLite. When the app starts, unfinished albums continue from the first step that is not done.
- **Where it fails:** albums are processed one at a time.

### Embeddings
- **What:** OpenCLIP turns each photo into 512 numbers. Photos with similar content get similar numbers.
- **Why this:** it was trained on photos with their captions, so photos and words can be compared with no training of our own.
- **How:** every list of numbers is scaled to length 1. Cosine similarity is then just multiplying two lists and adding up the result.
- **Where it fails:** it sees the whole scene. It does not know who a person is.

### Ceremony
- **What:** compares each photo with 3 to 5 written descriptions of each ceremony. This is zero-shot classification.
- **Why this:** we have no labelled photos to train on yet.
- **How:** if the best score does not lead the second by 0.15, the photo is unsure and takes the ceremony of a confident photo taken within 10 minutes.
- **Where it fails:** it can be confident and wrong. In a first trial on 40 photos of one Bengali wedding, five of the six daytime portraits were called bidaai instead of haldi. The time rule did not help, because the wrong photos were confident. The descriptions still need tuning.

### Repeats
- **What:** finds almost identical photos and keeps the sharpest.
- **Why this:** similarity alone would remove the same pose taken 20 minutes later. Time alone would remove two different photos taken seconds apart.
- **How:** two photos are repeats when similarity is at least 0.95 and they are at most 10 seconds apart. Sharpness is how strongly brightness changes between neighbouring pixels.
- **Where it fails:** 0.95 is a first guess and looks too strict. In the same trial, shots taken 0 to 2 seconds apart scored 0.90 to 0.93 and were both kept.
