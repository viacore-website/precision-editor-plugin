# Precision editor (Claude Code plugin)

Lets a few non-technical people edit the Precision Landscaping website with Claude Code, on their
own Claude subscription, holding their hand the whole way - in the style of Lovable: the chat on
one side, their live website on the other, refreshing as Claude edits.

Everyone works on ONE shared branch, `showdomain`. Every save is pushed there straight away and a
GitHub Action puts it on the show site (show.viacoremedia.com/precision-new) - no approval needed.
Nothing reaches the live site directly: "Go live" asks which waiting changes should go, builds a
`golive/<name>-<topic>-<time>` branch from main with just those (or the whole of showdomain), and an
Action opens the pull request into main with Kyle as reviewer. When Kyle merges it (merge commit),
another Action uploads it to the live site. Editors have full freedom over the website (forms,
scripts and server rules included); checks stop what would break it. Only `.github/`, `dev-files/`
and the generated portfolio pages are off limits. The workflows live in the website repo
(`.github/workflows/`), Kyle's setup in its `dev-files/EDITOR-SETUP-FOR-KYLE.md`.

This repository is a self-contained plugin **marketplace** (a catalog file plus one plugin). It is
public (it holds no passwords or keys; the website repo stays private).

```
START-HERE.md                          what Claude follows to install + set up a new editor (one pasted sentence)
.claude-plugin/marketplace.json        the catalog (one plugin)
plugins/precision-editor/
  .claude-plugin/plugin.json           name + version
  config.json                          repo, shared branch, show site, approver, pinned PHP / GitHub helper downloads
  bin/site                             the `site` command (on Claude's PATH while the plugin is on)
  scripts/site.py                      every editing step: status, start, switch, save, show, golive, note,
                                       find, undo-*, cancel, photo (newest/import/find/info/make),
                                       new-page, menu, setup-permissions, setup-preview
  scripts/health.py                    "does the site still work?" checks behind site check/save and the
                                       after-edit hook: tracking, menu, contact forms (ids the sending script
                                       needs, its address), scripts (syntax), PHP, .htaccess, links, tags
  tests/sandbox/                       break-it cases + the clone-every-page false-alarm test (sandbox paths)
  scripts/*.py                         hooks: session-start briefing, git guard (read-only git; changes go
                                       through `site`), edit guard, after-shell check, special characters
  hooks/hooks.json, hooks/register.tsx the hooks, and the live-preview bridge (a Claude Code mod)
  preview/router.php, preview/toolbar.js  the live preview server and the editor bar on every page
  skills/                              setup, start, edit-text, swap-image, blog-post, new-page,
                                       layout-and-design, show, go-live, request-for-kyle, undo, where-am-i
  tests/preview.test.ts                run with: claude plugin test plugins/precision-editor
```

## Getting an editor started

**Kyle prepares:** the editor's GitHub username, then invitations: **Write** on
`viacore-website/precision-landscaping-new` (the website). This plugin repo is public, so nothing to
invite there.

**The editor** needs a Mac (macOS 14+) or a Windows PC, the Claude desktop app signed in to their own
Claude plan that includes Claude Code, and the GitHub invitation accepted. They open the Claude app,
**Code** tab, start a session in any folder, and paste:

> Please set me up for the Precision Landscaping website editor. Read
> https://raw.githubusercontent.com/viacore-website/precision-editor-plugin/main/START-HERE.md and
> follow it step by step. I'm not technical, so explain each step in plain words and tell me exactly
> what to click.

Claude then does everything in that same session ([START-HERE.md](START-HERE.md) and the setup
skill), about half an hour in 6 numbered parts: developer tools (Mac) or Python (Windows), the plugin,
the GitHub sign-in, downloading the website, the photo tool and the live preview. Along the way they
click **Allow** on Claude's steps, **Install** / **Yes** on installers, **Authorize** on a GitHub page,
and **Trust** when the website folder first opens.

## Updating the plugin

Change files here, bump `version` in `plugins/precision-editor/.claude-plugin/plugin.json`, commit and push.
Every editor's next session pulls it (fast-forward only, never asking for a sign-in) and uses it
from the session after. Keep `bin/site` executable (`git update-index --chmod=+x
plugins/precision-editor/bin/site` when committing from Windows; session start also fixes it).
Test locally first:

```
claude plugin validate .
claude plugin test plugins/precision-editor
claude --plugin-dir plugins/precision-editor
```
