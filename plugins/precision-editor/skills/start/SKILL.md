---
name: start
description: Name the piece of work before editing the Precision Landscaping website, or carry on with an earlier one (for example when Kyle asked for tweaks). Use before ANY edit to the website, whenever the person says what they want to change and no suitable change is open, or when they want to return to earlier work.
---

# Start (or pick up) a change

Everyone edits ONE shared copy of the website: it already has every colleague's saved work, so there is
nothing to copy or open. A "change" is just the name for one piece of work, so that later the person can
choose which pieces go live: one blog post, one page's text, one set of photos. Keep it to ONE thing; for
two unrelated requests, do them as two changes, one after the other, and say so in one sentence.

1. Run `site status`. Before starting, check the work exists (find the page, post or text first); do not
   name a change for something that turns out not to be there.
2. Decide:
   - **No change open, or the open one is about something else** ->
     `site start "<what the person wants, in a few words>"`. If the open one has unsaved edits, save them
     first (`site save "..."`) - they belong to it.
   - **The open change is about the same thing** (same page or topic, or a tweak Kyle asked for) -> keep
     working in it.
   - **They want to carry on with an earlier change** (e.g. "Kyle asked me to fix the pool post") ->
     `site switch "<a word or two from its name>"`. If it says that change is already live, start a new one.
3. Say nothing about this step to the person (no "I've opened a change"); carry on with the work
   (edit-text, swap-image, blog-post, new-page, layout-and-design).

If `site status` lists a colleague's change waiting on the same page, mention it once, in one calm
sentence, before the first edit ("Jo also changed this page recently; your edit goes on top of hers.").

Never show the person commands, file names or git words (not even "file": say "page"); say "change",
"save", "preview site", "go live", "send to Kyle".
