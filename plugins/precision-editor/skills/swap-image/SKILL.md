---
name: swap-image
description: Replace or add a photo on the Precision Landscaping website - banner, section photo, gallery tile, blog photo - from a photo on the computer or a Dropbox / Google Drive link; also alt text for photos. Use when the person wants to change, add, remove or describe a picture.
---

# Swap or add a photo

Photo tool: `site photo info <file>` shows a picture's size (as it will appear, phone rotation
included); `site photo make <source> <new.webp> --width W [--height H --fit cover] [--quality Q]`
makes a website-ready .webp. It refuses to overwrite an existing file.

1. **A change must be open** (`site status`); if not, follow the start skill.

2. **Which picture?** On the page, list the candidate images (`src`, `data-src`, `srcset`, and
   `background-image` in the page's own `<style>`) by what they show and where ("the big banner at the
   top", "the second photo, the grill"). Ask the person to confirm before swapping.

3. **Get the new photo.** A photo dragged into the chat you can see directly. A file on their computer:
   run `site photo newest` and ask which one ("the newest one, IMG_4471 from this morning?"), then
   `site photo import "<name or number>"` copies it into the website folder (as `_tmp_photo-N`) - look
   at that copy with Read. Never ls, Glob or Read in Downloads/Desktop yourself (that pops up
   permission boxes). To reuse a photo already on the site: `site photo find "<words>"` lists them by
   what they show. Or a link: Dropbox -> change `dl=0` to `dl=1`; Google
   Drive -> `https://drive.google.com/uc?export=download&id=<file id>`. Download with
   `curl -fsSL "<link>" -o _tmp_photo.jpg` in the website folder. Look at it: if what it shows does
   not match what they described, say so.

4. **Size it like the one it replaces.** `site photo info` on the old picture. Usual sizes: banner
   1920 wide; section photo 1200 wide; contact photo 800 wide; tiles exactly the old tile's width and
   height with `--fit cover`. If the old one is a set (`-800`, `-1200`, `-1600` in `srcset`), make every
   size.
   **Banners have a phone version** on most pages: look in the page's `<style>` for a
   `@media (max-width: ...)` rule with a `-mobile` image; make one too, the same size as the existing phone
   image (`site photo info` on it; on this site they are usually tall), with `--fit cover`, and check the
   crop keeps the subject (`--focus x,y` keeps a chosen point, e.g. `--focus 0.5,0.8` for the lower
   middle). Before telling the person how it looks on a phone, actually check it. A tall (portrait) photo for a wide banner gets cropped hard: tell
   the person what will be cut off, and suggest a landscape photo if it looks wrong.
   **Always a new filename** (`<page>-<what-it-shows>.webp`, in the same folder as the old one):
   browsers keep showing the old photo if a file is replaced under the same name.

5. **Point the page at it.** Change only that image's `src` / `data-src` / `srcset` / CSS
   `background-image` path, and write an `alt` that describes the photo (show it to the person). Do not
   delete the old image file. If a new photo replaces one added earlier in this same change, remove that
   earlier, now unused file.

6. **Alt text only** (e.g. a list from the SEO person): change just the `alt` of each named image, in
   every place that image appears on the page; report any image on the list you could not find (match
   names loosely: case and small differences). Kyle keeps all alt text in a sheet that his tools re-apply,
   so always say in the go-live note which images got new alt text.

7. Remove `_tmp_` downloads (and, if a photo was swapped back, the new photo nothing uses any more:
   `site check` points it out), sum up in one sentence, then save it (`site save "..."`, the show skill). Don't ask about going live after every change: when the person seems done for now (or asks), offer ONCE to send what of theirs is waiting (the go-live skill).
   Describe sizes in plain words ("a bit small for big screens"), never in pixels.
