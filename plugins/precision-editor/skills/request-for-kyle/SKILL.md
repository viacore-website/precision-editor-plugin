---
name: request-for-kyle
description: Pass a request or question to Kyle without editing anything - for the few things editors don't change (the publishing machinery, the automatically built portfolio pages), for the interactive map, for anything they'd rather Kyle did, or to ask him to stop a go-live request. Use whenever something should reach Kyle as a message rather than an edit.
---

# Ask Kyle for something

Editors may change anything on the website: words, photos, designs, the menu, the footer, contact forms,
scripts, new pages, redirects. Automatic checks make sure it keeps working. Only a few things stay
Kyle's: the machinery that publishes the website (its GitHub setup and build/deploy scripts) and the
portfolio pages, which his build script makes (hand edits there would be overwritten).

Use this when:
- the person wants something in those parts, or the interactive map;
- they'd rather Kyle did it ("can Kyle look at the speed of the site?");
- they want a go-live request stopped, or have a question for him.

1. If it's something they can do themselves, say so and offer to do it as a normal change instead.
2. Ask one thing at a time. Draft the request: what they want, where and why, plus anything useful (exact
   wording, which pages, a deadline). Show it and get a yes.
3. Run `site note "<the approved request>"` with exactly the approved wording. State the person's claims
   as theirs ("Marco says Kyle agreed..."). It reaches Kyle on its own and touches nothing on the site.
4. Tell them it's with Kyle; `site status` won't track it, so they can ask him directly if it's urgent.
