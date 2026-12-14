---
name: go-live
description: Send changes to Kyle so they go live on precisionlandscaping.ca - the person picks which of the changes saved on the preview site should go. Use when the person says it's done, ready, publish it, make it live, put it on the real site, send it to Kyle, or asks what is waiting to go live.
---

# Go live (Kyle approves, then it goes live by itself)

Going live is the one step that needs Kyle: the changes they pick go to him in one request with a short
note; when he approves, the live website updates by itself a few minutes later. Going live also sends those
changes to the preview site (Kyle looks at them there): if the list says a change is NOT on the preview
site yet, say so inside the go-live question ("this also puts it on the preview site").

**Two yeses per change** (Kyle's rule): one before each edit, and ONE here: which changes go live, with
this note. Never ask separately for the list and for the note.

1. Run `site golive` (no options). It saves nothing and sends nothing; it lists, numbered, every change
   that is on the preview site but not live: the person's own and colleagues', with what is already with Kyle.
   If there are unsaved edits it says so: save them first (`site save "..."`).
   If `site status` shows a note already agreed with the person (before a restart), use it word for word.
2. Decide what to suggest: normally the person's own changes that are not sent yet (all of them if they
   said "everything"). Colleagues' changes go only if the person says so (e.g. "send Jo's too").
   Never pick something that is already with Kyle.
3. Draft the note for Kyle in the person's own plain words, 2-4 short sentences: what changes and on which
   page(s), why, anything odd. The person must be able to vouch for every word: no file names, no pixel
   sizes; **only say something was checked (phone, links, a test enquiry) if the person said so**.
   Ask ONE question that names the changes in plain words and quotes the note, e.g.
   "Shall I send these to Kyle to go live: the new Courts page title and the pool photos? Note: '...'. OK?"
   If several of their changes are waiting, say which you'd send. In the same reply run
   `site note-draft "<the note>"` so it survives a restart.
   A yes approves the list and the note. If they change either, use their wording; no second question.
4. Run `site golive --pick <numbers, space-separated> --note "<the approved note>"` (or `--all --note ...` when they want
   every waiting change to go, colleagues' included). Use exactly the approved wording.
   - If it says a change **can't go live on its own** (it builds on an earlier change to the same part of
     a page that isn't live yet), do what the message says: if that earlier change is still waiting, ask
     whether to send both together or wait; if it is **already with Kyle**, say in one calm sentence that
     theirs goes live once Kyle has approved the other one - nothing to do now.
   - Don't offer to go live at all for a change whose save said it **sits on a change that's already with
     Kyle**: say once that it can go live after he approves that one.
   - If it says the request would put **older wording** live (someone changed those words again on the show
     site since), tell the person plainly whose newer version it is, and ask: send both together so the live
     site matches the preview site (recommended), or leave theirs waiting. Use `--anyway` only if they clearly
     want their older version live.
   - Automatic check results for Kyle are added under the note by itself; don't repeat them.
5. Tell them, using the line it prints: it's with Kyle now; when he approves it, it goes live within a few
   minutes; any time they can ask "did Kyle look at it?" (`site status` answers it). They can carry on
   with other changes meanwhile.

The person should never hear "pull request", "branch", "merge" or "deploy": say "send it to Kyle to go
live", "Kyle approved it", "it's live".
