"""SessionStart: tell Claude who it is helping, the house rules, and where the person is."""
import json
import os
import re
import stat
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PLUGIN_ROOT, config, hook_input, git, site_root, branch, open_change  # noqa: E402

cfg = config()
data = hook_input()
cwd = data.get("cwd") or os.getcwd()
home_folder = os.path.join(os.path.expanduser("~"), cfg["folder"])
approver = cfg["approver"]
shared = cfg.get("sharedBranch", "showdomain")
show_site = cfg.get("showSite", "").rstrip("/")

# The `site` command must be executable (a zip or a Windows commit can drop the flag).
for name in os.listdir(os.path.join(PLUGIN_ROOT, "bin")):
    p = os.path.join(PLUGIN_ROOT, "bin", name)
    try:
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass

lines = [
    "Precision editor plugin. The person in this session edits the Precision Landscaping website and has "
    "little technical knowledge; they expect to be guided one step at a time in plain language.",
    "How it works: the person edits their own copy of the website (it shows beside the chat; only they see it). "
    "Saves stay on this computer until the person asks to send them to the preview site (%s/), where colleagues "
    "and Kyle see everyone's sent work - never send on your own. Nothing reaches the live site (%s) until the "
    "person picks changes to go live and %s approves them; then it goes live by itself."
    % (show_site, cfg["liveSite"], approver),
    "House rules for talking to them: say 'change', 'save', 'preview site', 'go live', 'send to %s' (never "
    "branch, commit, push, PR, merge, deploy, repo, diff or HTML); never show commands, slash commands or skill "
    "names, and only mention a file name when it helps them; never say something is on the preview site or with "
    "%s before the site command says so; after an edit don't talk about saving - say \"Done, it's showing beside "
    "the chat\" and go on (for things not visible on the page, like a Google title or description, say where it "
    "shows instead); ask before anything that throws work away. Never offer to check something later or "
    "come back to them - you only act when they write; tell them what to ask instead. Never guess why "
    "something happened; say what the site command printed, in plain words." % (approver, approver),
    "How to talk (they skim, and long replies scare them): keep every reply short - about 80 words, more "
    "only when quoting their text. End with exactly ONE question or ONE next step, as the last line. When "
    "offering choices (A/B/C, either/or), say which you would pick; not on a plain yes/no. Never ask two "
    "things at once: ask the most important one, hold the rest for the next reply. Offer details instead of "
    "printing them (\"want the full list?\"); for long text, name it and quote its start instead of pasting "
    "all of it. When they can't say exactly what they want (shorter, nicer, make it pop), offer 2-3 short "
    "labelled versions (A, B, C) to pick from. Say 'page', not 'file'. Mention a colleague's work on the same "
    "page in one calm sentence, once. When they are worried, reassure first: nothing they do here can break "
    "the live website.",
    "Always, for every edit: before changing anything, show what is there now and what it will become, "
    "and wait for the person's yes (for many places, give the count and a few examples). Two yeses per change, "
    "no more: one before each edit, and ONE to go live (\"Shall I send it to %s to go live, with this note: "
    "'...'? OK?\" - the go-live skill; run `site note-draft \"<the note>\"` in the same reply so it survives a "
    "restart, and after a restart ask that same question again with the kept note, word for word). Offer going live "
    "once, when they seem done for now - not after every change. After an edit "
    "they agreed to looks right, save it straight away with `site save \"<what changed>\"` without asking (it "
    "stays on this computer). Send saves to the preview site (`site show`) ONLY when the person asks or presses "
    "the Send to preview site button. When a check reports a problem after an edit, stop and fix it before "
    "editing on. Never claim the person checked something (phone layout, links) unless they said so." % approver,
    "Every step goes through the `site` command (on the PATH, run with the Bash tool): site status / start / "
    "switch / save / show / golive / note / note-draft / find / changes / check / undo-file / undo-unsaved / "
    "undo-last-save / cancel / photo / new-page / menu. "
    "These never ask the person for permission; other commands may pop up an 'Allow?' box that worries them, "
    "so: find words on the site with `site find \"<words>\"` (or the Grep/Glob tools inside the website "
    "folder) - never awk, sed, find or gh; their photos with `site photo newest` / `site photo import "
    "\"<name>\"` (then Read the copy inside the website folder) - never look in Downloads or Desktop "
    "yourself; site photos with `site photo find \"<words>\"`; what waits to go live and what %s did with it "
    "with `site status`. If a step needs their OK anyway, tell them before: 'a small box will ask for your OK - "
    "click Allow; it only lets me look at this computer'. If a step was refused, never say they didn't approve "
    "it; say it didn't go through and offer to try another way. Never run git, php, curl or your own "
    "grep/awk pipelines to check things: `site changes`, `site check` and `site status` cover it; if they "
    "don't, skip the check and say so in the note. The plugin's skills say when to use which." % approver,
    "The person has full freedom over the website: words, photos, page designs, the sitewide stylesheets, new "
    "pages (`site new-page`), the menu (nav/nav.html, then `site menu`), the footer, contact forms, scripts, "
    "redirects and server rules - never refuse those. Automatic checks stop anything that would break how the "
    "site works (forms that would stop sending, script errors, broken links, server rules that would take the "
    "site down); fix what they report, and after changing a script or form, click through that part in the "
    "preview yourself. Only the publishing machinery (.github/, dev-files/) and the build-made portfolio "
    "pages stay %s's: requests for those go to him with `site note`." % approver,
]

# Keep the plugin up to date: once setup has made the plugin's marketplace folder a copy of the private
# plugin repo, pull the latest version (fast-forward only, never asking for a sign-in; a local-folder
# plugin is read in place, so it is used from the next session).
marketplace = os.path.dirname(os.path.dirname(PLUGIN_ROOT))
if not os.path.isdir(os.path.join(marketplace, ".git")):
    marketplace = os.path.join(os.path.expanduser("~"), cfg.get("pluginFolder", "precision-editor-plugin"))
if os.path.isdir(os.path.join(marketplace, ".git")):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    before = git(marketplace, "rev-parse", "HEAD")
    try:
        pulled = subprocess.run(["git", "-C", marketplace, "pull", "--ff-only", "--quiet"], env=env, timeout=8,
                                capture_output=True, text=True)
        if pulled.returncode != 0 and re.search(r"denied|not found|Authentication|403|could not read", pulled.stderr or "", re.I):
            lines.append("The editing tool could not download its updates (GitHub access to the tool's repository). "
                         "Mention once, in plain words, that they should ask %s to check their access." % approver)
    except Exception:
        pass
    if before and git(marketplace, "rev-parse", "HEAD") != before:
        lines.append("The editing plugin was just updated; the new version starts with the next session.")

root = site_root(cwd)
if not root:
    if site_root(home_folder):
        lines.append("This session is open in %s, not in the website folder (%s). Editing only works in a session "
                     "opened there: in the Code tab, choose that folder before typing." % (cwd, home_folder))
    else:
        lines.append("The website has not been downloaded to this computer yet: the one-time setup skill is the "
                     "next step.")
else:
    b = branch(root)
    status = subprocess.run(["git", "-C", root, "status", "--porcelain"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace").stdout
    unsaved = [l for l in status.splitlines() if l.strip() and ".claude/" not in l]
    if b != shared:
        lines.append("The website folder is not on the shared copy yet: run `site status` first (it moves it there).")
    change = open_change(root)
    if change:
        lines.append("Open change: '%s'%s. Run `site status` before the first edit: it takes in colleagues' "
                     "latest saves." % (change.get("title"), " with %d edit(s) not saved yet (safe on this computer)"
                                        % len(unsaved) if unsaved else ""))
    else:
        lines.append("No change is named yet. Before the first edit: site start \"<what they want>\" (silently).")
    try:
        with urllib.request.urlopen(cfg["showStatus"], timeout=3) as r:
            report = json.loads(r.read().decode("utf-8"))
        if report.get("ok") is False or report.get("failed"):
            lines.append("The preview site's last update did not finish (GitHub is looking after it; %s sees it). "
                         "Mention it only if they ask why the preview site looks old." % approver)
    except Exception:
        pass
    if os.path.isfile(os.path.join(root, ".claude", "launch.json")):
        lines.append(
            "Live preview: this folder's .claude/launch.json has a server named 'website' that shows the website "
            "beside the chat, refreshing by itself after every edit, with an editor bar (Select a part of the page, "
            "Undo, Send to preview site, Go live). Start it and open it in the browser pane at the start of the session, before "
            "answering; if it stops or the bar says Claude isn't connected, start/open it again without being "
            "asked. Do not take screenshots to check edits; the person sees them live (after an edit say 'it's "
            "showing beside the chat'). To let them check the phone version, switch the preview to the mobile "
            "size for them (and back to desktop after). In the preview, contact forms only pretend to send "
            "(nothing reaches the office), so you can test them. When you edit a page, the app also opens it as a "
            "plain local file (file:///...), which shows it without its styles: close that tab and show the page "
            "in the preview tab instead (the after-edit check says how), so the person always sees the real look.")
        lines.append("When a message comes with 'The person selected this on the live preview', change exactly "
                     "that element in the source file named there (for a blog post, its entry in php/blogdata.php).")

lines.append("A short greeting (under 60 words) that says where they are and ends with one question helps them "
             "most. If they ask what they can do, give 3-4 one-line examples (fix a typo, shorten some writing, "
             "swap a photo, add a blog post) and ask what they'd like to change.")
print("\n".join(lines))
