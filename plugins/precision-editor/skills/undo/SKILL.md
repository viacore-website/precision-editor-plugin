---
name: undo
description: Undo safely - put back one page or photo, throw away edits since the last save, take back the last save, or take back the whole change. Use when the person says undo, go back, start over, I messed up, cancel this, or when something went wrong.
---

# Undo, safely

Reassure them first: nothing here can affect the live website. (If `site status` says Kyle approved
something, that part may be live already: undo it with a new edit, and it goes live like any other change.)

Use `site changes` to see what the open change did (before -> after, and its saves). If they have more
than one change and it's not obvious which they mean, ask which one, naming them in plain words
(`site switch` picks one up).

**One part back** ("just the old photo back", "keep the price"): describe only the result ("I'll put the
old top photo back; your new price stays. OK?"), then put that part back with an edit, using the
before-value `site changes` shows, and save it. Never explain saves or steps.

If it's clear what they want undone (usually your last edit), name it and ask "Put it back?". Only when
it's unclear, offer the choices below in plain words. Never add `--yes` on your own: show what will be
lost and wait for their yes. Undo only ever touches the person's own work; colleagues' saves stay.

- **Put one page or photo back** -> `site undo-file <file> [...]` (as at the last save);
  `--from-start`: without anything this change did to it (colleagues' edits to it stay);
  `--live`: exactly as on the live site. The result is an unsaved edit: save it.
- **Throw away everything since the last save** (asks) -> `site undo-unsaved`, then `--yes`.
- **Take back the last save** (asks) -> `site undo-last-save`, then `--yes`. It adds a new save that
  undoes it (so it can be redone); it reaches the preview site when they next send their saves there.
- **Take back the whole change** (asks) -> `site cancel`, then `--yes`. If it was already sent to the preview
  site, it disappears from there once they send their saves again; it was never live. If part of it is already with Kyle to go live, it refuses: offer
  to ask Kyle to stop that request (request-for-kyle).

If something looks broken and none of these clearly fits, do not experiment: run `site status`, explain
what you see in plain words, and suggest sending Kyle a screenshot of the conversation.
