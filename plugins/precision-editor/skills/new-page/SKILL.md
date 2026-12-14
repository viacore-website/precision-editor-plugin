---
name: new-page
description: Create a brand-new page of any kind - a new city (location) page, a new service page, a landing page, an "about" or promo page - and optionally add it to the menu. Use whenever the person wants a page that does not exist yet.
---

# New pages

Editors may make any new page. Automatic checks make sure it works (menu, footer, contact forms,
tracking, links, its address for Google); what it says and how it looks is up to the person.

1. **What and where.** Ask for the copy first ("paste it here, or tell me the name of the downloaded
   doc"), one thing at a time. Work out what kind of page it is, its address and its Google title and
   description yourself; ask only what is still missing. Images inside a doc are usually layout
   screenshots, not photos: ask for real photos only if the page needs new ones. Notes in a doc like
   "as seen on the Vaughan page" mean: keep that section from the page you copy.
2. **Pick the page to copy** - the existing page that looks most like what they want:
   - a new city for a service: that service's Vaughan page, `<service>/vaughan.html`;
   - a new service: the closest service page (e.g. `concrete-pools.html` for a pool type,
     `icf-pools.html` as a plain service layout);
   - anything else: the page whose look they like ("like the Muskoka page") - or ask them which page
     it should feel like, naming two or three by what they show.
   Address: small letters and dashes, in the folder its siblings use (`deck-installation/guelph.html`,
   `outdoor-saunas.html`). Check it doesn't exist yet (`site find`). If it already exists because a
   colleague made it (`site status` lists their waiting change), don't make a second one: offer to add
   to theirs as a new change of the person's own (it can go live once theirs has).
3. **Plan, one yes.** Summarise in plain words: "I'll make a new page for Guelph decks, starting from
   the Vaughan deck page: new title, intro and FAQ from your doc, same photos for now. OK?"
4. **Make it:** `site new-page <page to copy> <new page>`. It copies the page exactly (menu, footer,
   contact forms, tracking, scripts), fixes its links for the new folder, sets its address for Google
   and adds it to the list of pages Google reads. Never write a whole page by hand.
5. **Make it its own:**
   Make every change with the Edit tool (many small Edits are fine) - never a python/sed script or
   shell command: those pop up an "Allow?" box for the person and skip the checks.
   - `<title>`, meta description and the `og:`/`twitter:` titles and descriptions; the main heading
     (one `<h1>`); the words and photos (swap-image skill for photos).
   - Structured data in `<head>`: service and city names, area, geo coordinates for a city; FAQ
     answers in step with the visible FAQ (plain text, valid JSON). Never add ratings or reviews.
   - Remove sections it doesn't need, add new ones, restyle freely (layout-and-design skill) - but
     keep the menu, `<script>` lines and tracking tags as they are, and keep contact forms working.
     Need a contact form? Copy a whole form section from another page (its ids are what the sending
     script looks for); never write one from scratch.
   - A city page: add the city to the "View all service areas" list on the service's other city pages
     and its main page (see how `deck-installation.html` links `deck-installation/<city>.html`).
     The interactive map is Kyle's: mention in the note that the city needs switching on there.
6. **In the menu?** Only if they want it there - ask once, at the end: "Should it be in the menu too?
   It would show on every page." If yes, edit `nav/nav.html` (links there are written as seen from the
   home page, e.g. `outdoor-saunas.html`; copy a neighbouring menu item's exact markup, in both the
   desktop menu and the phone menu), then `site menu` to put it on every page. Show the menu in the
   preview, desktop and phone-sized.
7. `site check`, fix any PROBLEM, then save it straight away (`site save "..."`, the show skill). The copied
   contact form was already test-sent on the page it came from, so saving needs no test send unless you
   changed the form. Then ONE reply with ONE question, folding in what `site check` asked you to tell them
   (e.g. "Most of the text is still the courts page's - shall I rewrite the rest for putting greens? Have a
   read in the preview."); the menu question (step 6) comes in a later reply. Don't ask about going live
   after every change: when the person seems done for now (or asks), offer ONCE (the go-live skill).
