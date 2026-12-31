# Photos and data

We use different photos for different jobs, because one source cannot do everything.

| Job | Photos | Why |
|---|---|---|
| Demo album and video | 41 open-licence photos of one real wedding, from Wikimedia Commons | Same bride everywhere, real repeats and real camera times. Free to use with credit |
| Repeats accuracy | 20 to 30 of my own phone photos | Real shots with real camera times |
| Face grouping accuracy | Phone photos of 3 or 4 friends who agreed | Real faces in different light |
| Ceremony accuracy and training | About 100 or more real photos from Wikimedia Commons | Real ceremonies. The couple does not need to match |

## Rules

- Never report accuracy measured on the demo photos as the accuracy of the app. We picked them ourselves and used them to choose the thresholds.
- Never use a demo photo, or another photo from the same wedding, in the ceremony test.
- Say in the README and the video that the demo photos are open-licence photos of one real wedding, and credit them. The licence is CC BY-SA 4.0, so share the finished album under the same licence.
- The people in the demo photos are real. Never invent names, relations or stories about them.
- Do not use Unsplash or Pexels. Their terms restrict AI and machine learning use.
- For every open-licence photo, including the demo photos, save the title, author, licence and link: in `docs/demo_credits.csv` for the demo and `docs/ceremony_photos.csv` for the ceremony test photos. Skip photos without an open licence.
- The app must never use a file name to guess a ceremony, a person or a repeat.

## Folders (none of these go into Git)

```
data/
  demo/        open-licence demo photos
  demo_timed/  the same photos with their times, ready to upload
  eval/
    repeats/   my phone photos + labels.csv
    faces/     friends' photos + labels.csv
    ceremony/  Wikimedia Commons photos. Labels and credits are in docs/ceremony_photos.csv
  albums/      created by the app
```

`docs/demo_photos.csv` lists the demo photos with their time, correct ceremony and repeats. It has two uses:

1. A script writes `taken_at` into each photo's EXIF `DateTimeOriginal`.
2. Tests compare the app's answers with it. The app itself must never read it.

## The demo photos

One Bengali wedding in Kolkata on 29 May 2023, photographed by Goutam1962: the haldi in the afternoon and the shaadi at night. `scripts/download_demo_photos.py` downloads the photos listed in `docs/demo_credits.csv`.

- 18 haldi and 23 shaadi photos, in the order they were taken
- 12 repeats, taken 0 to 17 seconds apart in bursts
- Downloaded copies lose their camera time, so our script writes the real one back
- Photo 31 has no time on purpose, to test the file-order rule
- The labels in `docs/demo_photos.csv` were made by eye

**Expected after removing repeats:** 29 photos kept and 12 spares. The app may keep any photo of a group, because it chooses the sharpest one.

**What this wedding cannot test:** mehndi, reception and bidaai, a photo with no faces, and the same pose much later. Tests with made-up data cover the last two.

## My phone photos for the repeats test

Use the first 6 in phase 1 to choose the thresholds. In phase 6, take 20 to 30 **new** ones with the same idea and measure on those only.

| Photos | How to take them | Correct answer |
|---|---|---|
| 1, 2 | Same shot, 3 seconds apart | Repeat |
| 3 | Same shot, 5 minutes later | Keep |
| 4, 5 | A different scene, 3 seconds apart | Repeat |
| 6 | Something completely different | Keep |

Move them by AirDrop, cable or Google Drive, not WhatsApp, which usually removes the time. On an iPhone, choose Settings, Camera, Formats, Most Compatible, so photos are saved as JPG.

## Real ceremony photos for phase 6

- Take them from Wikimedia Commons categories such as "Wedding ceremonies in India" and "Mehndi".
- Label them by hand with one ceremony each. Leave out photos that a person cannot decide on.
- Save a `wedding_id` for each, so photos from one wedding never appear in both training and testing.
- Turn off the time rule in this test, because the photos come from unrelated weddings.
- Bidaai photos may be hard to find. If a ceremony has fewer than 10 test photos, report it as "too few to judge".
