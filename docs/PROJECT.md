# Project

## In one line

The couple's chosen photos go in, and a beautiful album arranged by ceremony comes out, which they can change just by typing.

## The problem

FotoOwl helps wedding photographers share photos. Guests take a selfie and see their own photos, and the couple picks favourites for the album.

From what is shown on FotoOwl's website, its part ends there. The photographer downloads the chosen photos as a ZIP and designs the album in other software, or pays a designer.

**Our app covers the next step:** ZIP of chosen photos to finished album design.

AI album tools already exist elsewhere, so we do not claim this is a new invention. The pitch is that FotoOwl's customers have to leave FotoOwl to finish the job, and this would keep them there.

## Who uses it

- **The photographer** uploads the ZIP, names the people once and downloads the print files.
- **The couple and family** look through the album and ask for changes by typing.

## What makes it stand out

1. **AI art director:** the AI looks at its own finished page, scores it, fixes it and looks again.
2. **Change by typing:** "Add a photo of the sacred fire" updates the album.
3. **Measured results:** we show how often each AI part is right, and what improved.
4. **Premium look:** it should look like a designer made it, not a template.

## What premium means here

- One big photo with empty space around it, and never a crowded page
- At most 4 photos on a page
- One or two elegant fonts, and no decorative effects
- Colours taken from the photos
- Photos on the same page match in light and colour
- The album tells a story from haldi to bidaai

We build **one style, Editorial**: large photos, clean text and plenty of white space, like a magazine.

## Scope of the demo

- 41 open-licence photos of one real wedding, making an album of about 8 pages
- Ceremonies: haldi, mehndi, shaadi, reception, bidaai, other
- Runs on one Mac for one user, with the tools a real product would use: PostgreSQL, a job queue, S3 storage and Docker. This shows how it could grow, but we have not tested it with many users

**Out of scope:** login, payments, mobile app, several users at once, video, and real FotoOwl integration.

## Photos

The demo album uses open-licence wedding photos, and the video says so and credits them. They show one real Bengali wedding, with its haldi and shaadi on the same day. Accuracy is measured separately on other real photos. See `docs/DATA.md`.
