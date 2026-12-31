# Photos and data

We use different photos for different jobs, because one source cannot do everything.

| Job | Photos | Why |
|---|---|---|
| Demo album and video | Open-licence wedding photos, for example from Wikimedia Commons | Real ceremonies, free to use with credit. The people differ between photos |
| Repeats accuracy | 20 to 30 of my own phone photos | Real shots with real camera times |
| Face grouping accuracy | Phone photos of 3 or 4 friends who agreed | Real faces in different light |
| Ceremony accuracy and training | About 100 or more real photos from Wikimedia Commons | Real ceremonies. The couple does not need to match |

## Rules

- Never report accuracy measured on the demo photos as the accuracy of the app. We picked them ourselves and used them to choose the thresholds.
- Never use a demo photo, or another photo from the same wedding, in the ceremony test.
- Say in the README and the video that the demo photos are open-licence photos from different weddings, credit them, and say that the times were added by us.
- Do not use Unsplash or Pexels. Their terms restrict AI and machine learning use.
- For every open-licence photo, including the demo photos, save the title, author, licence and link in `credits.csv`. Skip photos without an open licence.
- The app must never use a file name to guess a ceremony, a person or a repeat.

## Folders (none of these go into Git)

```
data/
  demo/        open-licence demo photos + credits.csv
  eval/
    repeats/   my phone photos + labels.csv
    faces/     friends' photos + labels.csv
    ceremony/  Wikimedia Commons photos + labels.csv + credits.csv
  albums/      created by the app
```

`docs/demo_photos.csv` lists the demo photos with their time, correct ceremony and repeats. It has two uses:

1. A script writes `taken_at` into each photo's EXIF `DateTimeOriginal`.
2. Tests compare the app's answers with it. The app itself must never read it.

## Choosing the demo photos

Use open-licence wedding photos, for example from Wikimedia Commons. Save the credit details when you download each photo, not later.

`docs/demo_photos.csv` is still to be filled in. The checks in `docs/PHASES.md` need these cases in it:

- A repeat: two almost identical photos a few seconds apart
- Two similar photos about 20 minutes apart, which must both be kept
- A photo with no clear ceremony, taken close in time to clear ones
- A photo with no time saved
- A photo with no faces
- An emotional hug, for the search by meaning

**Expected after removing repeats:** to be updated from `docs/demo_photos.csv`. The app may keep either photo of a pair, because it chooses the sharper one.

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
