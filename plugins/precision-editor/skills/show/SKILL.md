---
name: show
description: Save edits on this computer, and send them to the preview site (show.viacoremedia.com/precision-new) ONLY when the person asks - "send it to the preview site", "put it on the preview", "show the others", or the Send to preview site button. Use after every edit the person agreed to (saving), and when they ask to send, share a link, or see it on the preview site.
---

# Save (on this computer), and the preview site (only when asked)

Two different places:
- **Their copy, beside the chat** (the live preview): every edit shows there straight away. Only they see it.
- **The preview site** (the "Preview site" line of `site status`): the website as everyone's SENT work makes
  it, for colleagues and Kyle to look at. It is NOT the live site: nothing reaches precisionlandscaping.ca
  until the person asks for it to go live and Kyle approves (the go-live skill).

**Save after every edit the person agreed to**, once it shows right beside the chat: run
`site save "<one plain sentence: what changed, on which page>"`. Don't ask first and don't announce it -
the person's yes to the edit covers it. The save stays on this computer; it keeps their work safe and lets
them undo, and nobody else sees it.

- If `site save` refuses because a check found a PROBLEM, fix it (each message says how) and save again;
  tell the person only that you're tidying something up.
- If it says the edit **sits on a colleague's change** that isn't live yet, tell the person in one calm
  sentence that this one can only go live together with (or after) theirs - and if theirs is already with
  Kyle, that it goes live once he's approved it.

**Send to the preview site ONLY when the person asks** ("send it to the preview site", "put it on the
show site", "let Kyle/the client see it", or the **Send to preview site** button on the bar). Never send on
your own, and never as a side effect of something else. You may mention ONCE, when they seem done for now,
that their changes are only on their computer and the preview site doesn't have them yet - as information,
not a push.

When they ask: run `site show` (Bash timeout 300000). It sends every save on this computer, waits until
the preview site has them and prints the links. Give ONE link - the page they changed (a blog post is at
`<preview site>/blog/<slug>`); more only if asked. Say in one sentence that it's not live, and that
colleagues and Kyle can see it there. If it is still updating, say so: in a minute or two they can ask
"is it up yet?" (you can't check by yourself later).

- If it says **a colleague changed the same spot** (their version is now in place, and the person's edit is
  back on top with both versions marked COLLEAGUE'S SAVED VERSION / THE PERSON'S EDIT): combine them so both
  intentions survive, remove the marker lines, `site save`, then `site show` again. If they truly
  contradict, ask the person which to keep, describing the colleague's version plainly. One calm sentence to
  the person: someone else was editing the same spot and you've fitted the two together.
- If GitHub couldn't be reached, the saves are safe on this computer; try again later.

**Phone check:** offer to show the phone version yourself (switch the live preview to the mobile size,
then back), or suggest opening the preview-site link on their phone once it's sent.

Going live is separate (the go-live skill): offer it ONCE when the person seems done for now, not after
every change.
