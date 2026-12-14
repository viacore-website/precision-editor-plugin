"""`site` - every step of editing the Precision website, done the same safe way each time.

Everyone works on ONE shared copy of the website (the showdomain branch). Saves stay on the person's
own computer until they ask to send them to the preview site (`site show`, or the "Send to preview
site" button): then they go onto the shared copy and GitHub puts them on the preview site
(show.viacoremedia.com/precision-new) a minute or two later. Nothing reaches the live site until the
person asks for it: `site golive` sends the changes they pick to Kyle, who approves them and they go live.

Claude runs these instead of typing git commands, so the steps never vary, nothing can be forced or
lost, and the editor gets one "allow" rule (Bash(site:*)) instead of dozens.

  site status                         where things stand: open change, unsaved edits, preview site, what waits to go live
  site start "<what, in a few words>" name the piece of work the next edits belong to
  site switch "<change>"              carry on with one of the person's earlier changes
  site save "<one plain sentence>"    save the edits on this computer (only the person sees them)
  site show ["<sentence>"]            send the saves to the preview site (only when the person asks); print its links
  site golive                         list what is on the preview site but not live yet (numbered)
  site golive --pick N [N...] --note "<note for Kyle>"   send those changes to Kyle to go live
  site golive --all --note "<note for Kyle>"             send everything waiting
  site note "<request for Kyle>"      ask Kyle for something (no edits)
  site new-page <copy-of> <new-path>  a new page: an exact copy of an existing page, moved to its new address
  site menu                           copy the menu (nav/nav.html) onto every page after changing it
  site undo-file [--from-start|--live] <file> [...]  put files back (last save / before this change / as live)
  site undo-unsaved [--yes]           throw away every edit since the last save
  site undo-last-save [--yes]         take back the person's last save (as a new save on top)
  site cancel [--yes]                 take back the whole open change (if it isn't live yet)
  site find "<words>"                 where on the site some words appear (pages and blog posts, in plain names)
  site changes                        what this change does so far, page by page, before -> after (and its saves)
  site check                          does everything still work? (pages, forms, scripts, blog, server rules)
  site note-draft "<note for Kyle>"   keep the agreed go-live note (survives closing Claude)
  site photo newest|import|find|info|make ...   photos (see scripts/image.py)
  site setup-permissions [--auto-edits]  (setup) pre-approve the editing steps in the person's settings
  site setup-preview                  (setup) install the live preview for this website folder

Output is plain text for Claude to read; the lines starting "Tell the person:" are meant for
the editor, in plain words.
"""
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (PLUGIN_ROOT, config, is_protected, why_protected, is_style_source, min_of,  # noqa: E402
                    has_min_copy, notes_dir, open_change)
import health  # noqa: E402

CFG = config()
APPROVER = CFG.get("approver", "Kyle")
SHARED = CFG.get("sharedBranch", "showdomain")
UP = "origin/" + SHARED
LIVE_BRANCH = CFG.get("liveBranch", "main")
LIVE_REF = "origin/" + LIVE_BRANCH
GOLIVE = CFG.get("goLivePrefix", "golive/")
REQUEST = CFG.get("requestPrefix", "request/")
SHOW_SITE = CFG.get("showSite", "").rstrip("/")
GOLIVE_SUBJECT = "Go live:"
JUNK = re.compile(r"(^|/)(_tmp_[^/]*|\.DS_Store|Thumbs\.db|desktop\.ini)$")
CONFLICT_MARK = re.compile(r"^(<{7} |>{7} |={7}$)", re.M)


class Stop(Exception):
    """Ends the command with a message (exit code 2)."""


# ---- git ------------------------------------------------------------------------------------
def git(*args, check=True, root=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    r = subprocess.run(["git"] + list(args), cwd=root or ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    if check and r.returncode != 0:
        raise Stop("git %s failed: %s" % (args[0], (r.stderr or r.stdout).strip()[:500]))
    return r.stdout.strip() if r.returncode == 0 else None


def run(*args, root=None):
    """(returncode, combined output) of a git command; never raises."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    r = subprocess.run(["git"] + list(args), cwd=root or ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def find_root():
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        return None
    root = top.stdout.strip()
    origin = subprocess.run(["git", "-C", root, "remote", "get-url", "origin"], capture_output=True, text=True).stdout
    if CFG["repo"].lower() not in origin.lower().replace(".git", ""):
        return None
    return root


ROOT = None


def current_branch():
    return git("branch", "--show-current", check=False) or ""


def is_ancestor(a, b):
    return run("merge-base", "--is-ancestor", a, b)[0] == 0


def unsaved_files():
    """Edited, new or deleted files since the last save (Claude Code's own .claude/ left out)."""
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", errors="replace").stdout   # not stripped: the first column matters
    files = []
    for line in out.splitlines():
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path.startswith(".claude/"):
            continue
        files.append((line[:2].strip() or "?", path))
    return files


def fetch():
    """Bring in what colleagues (and Kyle) saved: the shared copy, the live version, open go-live requests."""
    rc, out = run("fetch", "--quiet", "--prune", "origin",
                  "+refs/heads/%s:refs/remotes/origin/%s" % (SHARED, SHARED),
                  "+refs/heads/%s:refs/remotes/origin/%s" % (LIVE_BRANCH, LIVE_BRANCH),
                  "+refs/heads/%s*:refs/remotes/origin/%s*" % (GOLIVE, GOLIVE))
    if rc != 0:
        if re.search(r"denied|not found|Authentication|403|could not read", out, re.I):
            raise Stop("GitHub refused the sign-in. Tell the person their GitHub access needs checking (setup "
                       "step 2) or to ask %s.\n%s" % (APPROVER, out[:300]))
        raise Stop("Could not reach GitHub (is the internet on?). Nothing was lost; try again in a minute.\n" + out[:300])


def slugify(text, limit=5):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    stop = {"the", "a", "an", "and", "or", "to", "of", "on", "for", "in", "my", "our", "page", "please", "change", "update", "with"}
    words = [w for w in re.findall(r"[a-z0-9]+", text) if w not in stop] or ["change"]
    return "-".join(words[:limit])


def me():
    name = git("config", "user.name", check=False) or "editor"
    return name.split()[0] if name.split() else "editor"


def names(people):
    people = sorted(people)
    if not people:
        return ""
    return people[0] if len(people) == 1 else ", ".join(people[:-1]) + " and " + people[-1]


# ---- staying on the shared copy -------------------------------------------------------------
def on_shared():
    """Make sure the website folder is on the shared copy (it always should be)."""
    b = current_branch()
    if b == SHARED:
        return
    if unsaved_files():
        raise Stop("The website folder is not on the shared copy (it is on '%s') and has unsaved edits. Tell the "
                   "person to ask %s before going on; nothing was changed." % (b or "no branch", APPROVER))
    if git("rev-parse", "--verify", "--quiet", "refs/heads/" + SHARED, check=False):
        git("switch", "--quiet", SHARED)
    else:
        fetch()
        git("switch", "--quiet", "-c", SHARED, "--track", UP)


def catch_up():
    """Take in colleagues' saves (never touching the person's unsaved edits)."""
    fetch()
    if is_ancestor(UP, "HEAD"):
        return ""
    if is_ancestor("HEAD", UP):
        rc, out = run("merge", "--quiet", "--ff-only", UP)
        if rc != 0:
            return ("A colleague just saved a page the person is also editing (%s); it will be combined at the next "
                    "save." % ", ".join(conflicting_names(out)))
        return ""
    if unsaved_files():
        return ""     # the person's own saves and edits: combined with colleagues' work when sent
    rc, out = run("-c", "rebase.autoStash=true", "rebase", "--quiet", UP)
    if rc != 0:
        run("rebase", "--abort")
        return ("A colleague changed the same spot as one of the person's saves that isn't on the preview site yet; "
                "the two get combined when it's sent (site show).")
    return ""


def conflicting_names(git_output):
    files = re.findall(r"^\s+(\S+)$", git_output, re.M)
    return files[:5] or ["a page"]


# ---- the open change ------------------------------------------------------------------------
def current():
    return open_change(ROOT)


def set_current(change):
    os.makedirs(notes_dir(ROOT), exist_ok=True)
    path = os.path.join(notes_dir(ROOT), "current.json")
    if change:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(change, f)
    elif os.path.exists(path):
        os.remove(path)


def require_change():
    if not current():
        raise Stop("No change is open. Name it first: site start \"<what the person wants>\"")
    return current()


def note_path(change_id):
    return os.path.join(notes_dir(ROOT), "%s.note.txt" % change_id)


def stored_note(change_id):
    try:
        return open(note_path(change_id), encoding="utf-8").read().strip()
    except OSError:
        return ""


def trailers(change, extra=None):
    lines = ["Change: %s" % change["id"], "Change-Title: %s" % change["title"], "Editor: %s" % me()]
    return "\n".join(lines + (extra or []))


# ---- saves on the shared copy, grouped into changes ------------------------------------------
SEP, END = "\x1f", "\x1e"


def commits(rng):
    """Commits in a range, oldest first: dicts with sha, author, when, subject, body, files, change fields."""
    out = git("log", "--reverse", "--no-merges", "--name-only", "--format=" + END + "%H" + SEP + "%an" + SEP + "%at"
              + SEP + "%s" + SEP + "%B" + SEP, rng, check=False) or ""
    result = []
    for chunk in out.split(END):
        if SEP not in chunk:
            continue
        sha, author, when, subject, body, files = (chunk.split(SEP) + [""] * 6)[:6]
        tr = dict(re.findall(r"^(Change|Change-Title|Editor|Cancelled|Took-Back): *(.+?) *$", body, re.M))
        result.append({
            "sha": sha.strip(), "author": author, "when": int(when or 0), "subject": subject, "body": body,
            "files": [f for f in files.strip().splitlines() if f.strip()],
            "id": tr.get("Change"), "title": tr.get("Change-Title") or subject, "editor": tr.get("Editor") or author.split(" ")[0],
            "cancelled": tr.get("Cancelled") == "yes", "took_back": tr.get("Took-Back"),
        })
    return result


def picked_from(rng):
    """Shas of shared-copy saves that were copied into a range ("cherry picked from commit X" lines)."""
    out = git("log", "--format=%B", rng, check=False) or ""
    return set(re.findall(r"\(cherry picked from commit ([0-9a-f]{40})\)", out))


def waiting_items():
    """What is saved on the shared copy but not live yet, grouped by change, oldest first.
    Each item: id, title, editor, commits (list), files, pages, with_kyle (bool/'part'), cancelled."""
    head = "HEAD" if is_ancestor(UP, "HEAD") else UP
    live = picked_from(LIVE_REF)
    pending = [c for c in commits("%s..%s" % (LIVE_REF, head)) if c["sha"] not in live]
    sent = sent_shas()
    items, order = {}, []
    for c in pending:
        key = c["id"] or "other"
        if key not in items:
            items[key] = {"id": key, "title": c["title"] if c["id"] else "Other work (%s's own)" % APPROVER,
                          "editor": c["editor"] if c["id"] else APPROVER, "commits": [], "files": set()}
            order.append(key)
        items[key]["commits"].append(c)
        items[key]["files"] |= set(c["files"])
    out = []
    for key in order:
        it = items[key]
        originals = {c["sha"] for c in it["commits"] if not c["took_back"] and not c["cancelled"]}
        taken = {c["took_back"] for c in it["commits"] if c["took_back"]}
        it["cancelled"] = it["commits"][-1]["cancelled"] or (bool(taken) and originals <= taken)
        shas = [c["sha"] for c in it["commits"]]
        n = sum(1 for s in shas if s in sent)
        it["with_kyle"] = (n == len(shas)) or ("part" if n else False)
        it["pages"] = pages_of(it["files"], it["commits"])
        out.append(it)
    return out


def sent_shas():
    """Shared-copy saves inside an open go-live request (a golive/* branch on GitHub)."""
    found = set()
    for ref in (git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/" + GOLIVE, check=False) or "").split():
        rng = "%s..%s" % (LIVE_REF, ref)
        found |= {c for c in (git("rev-list", "--no-merges", rng, check=False) or "").split()}
        found |= picked_from(rng)
    return found


def pages_of(files, commit_list=None):
    """Pages (and blog posts) a set of files stands for, in the names Claude uses with the person."""
    pages = set()
    for f in files:
        if f.endswith(".html"):
            pages.add(f)
        elif f.endswith("blogdata.php"):
            for c in commit_list or []:
                if f in c["files"]:
                    pages |= {"blog:" + s for s in blog_slugs_changed(f, c["sha"] + "^", c["sha"])}
            if not commit_list:
                pages |= {"blog:" + s for s in blog_slugs_changed(f, "HEAD")}
        elif not JUNK.search(f):
            pages.add(f)
    return pages


def blog_slugs_changed(blog, a, b=None):
    """Slugs of the blog posts whose entries changed between a and b (b None: the folder now)."""
    args = ["git", "diff", "-U0", a] + ([b] if b else []) + ["--", blog]
    diff = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    starts = [int(m.group(1)) for m in re.finditer(r"^@@ -\S+ \+(\d+)", diff, re.M)]
    if b:
        text = git("show", "%s:%s" % (b, blog), check=False) or ""
    else:
        try:
            text = open(os.path.join(ROOT, blog), encoding="utf-8", errors="replace").read()
        except OSError:
            text = ""
    lines = text.splitlines()
    rx = re.compile(r'"url"\s*=>\s*"blog-article\.php\?title=([A-Za-z0-9!_-]+)"')
    slugs = set()
    for start in starts:
        for i in range(min(start, len(lines)) - 1, -1, -1):
            m = rx.search(lines[i])
            if m:
                slugs.add(m.group(1))
                break
            if i < len(lines) - 1 and re.match(r"\s*\[\s*$", lines[i]):   # the entry starts above its url
                for j in range(i, min(i + 6, len(lines))):
                    m = rx.search(lines[j])
                    if m:
                        slugs.add(m.group(1))
                        break
                break
    return slugs or {"?"}


def show_url(page):
    if page.startswith("blog:"):
        return "%s/blog/%s" % (SHOW_SITE, page[5:])
    if page.endswith("index.html"):
        page = page[:-len("index.html")]
    return "%s/%s" % (SHOW_SITE, page)


def describe_pages(pages, limit=4):
    nice = sorted(p[5:].replace("-", " ") + " (blog post)" if p.startswith("blog:") else p for p in pages if p != "blog:?")
    return ", ".join(nice[:limit]) + (" and %d more" % (len(nice) - limit) if len(nice) > limit else "")


def change_commits(change_id):
    """This change's saves that are not live yet (oldest first)."""
    return [c for it in waiting_items() if it["id"] == change_id for c in it["commits"]]


# ---- sending saves to GitHub ----------------------------------------------------------------
def push_shared():
    """Send this computer's saves to the shared copy; take colleagues' saves in first."""
    for attempt in range(4):
        fetch()
        if not is_ancestor(UP, "HEAD"):
            # autostash: Claude Code rewrites its own tracked .claude/ files while it runs
            rc, out = run("-c", "rebase.autoStash=true", "rebase", "--quiet", UP)
            if rc != 0:
                if git("diff", "--name-only", "--diff-filter=U", check=False):
                    clash()
                run("rebase", "--abort")
                raise Stop("Taking in colleagues' saves did not work, so the save is only on this computer for now "
                           "(nothing is lost). Tell the person to ask %s.\n%s" % (APPROVER, out[:400]))
        if is_ancestor("HEAD", UP):
            return                                                          # nothing new to send
        rc, out = run("push", "--quiet", "origin", "HEAD:refs/heads/" + SHARED)
        if rc == 0:
            run("fetch", "--quiet", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (SHARED, SHARED))
            return
        if "non-fast-forward" in out or "fetch first" in out or "rejected" in out:
            time.sleep(2 + attempt * 3)                                     # a colleague saved at the same moment
            continue
        if re.search(r"403|denied|not found|Authentication|could not read Username", out, re.I):
            raise Stop("GitHub refused the sign-in, so the save is only on this computer for now (nothing is lost). "
                       "Tell the person their GitHub access needs checking (setup step 2) or to ask %s.\n%s"
                       % (APPROVER, out[:400]))
        raise Stop("Sending the save to GitHub failed (it is safe on this computer; the next save tries again):\n"
                   + out[:600])
    raise Stop("GitHub was busy with colleagues' saves; the save is safe on this computer. Run site save again in a "
               "minute (it sends it then).")


def clash():
    """A colleague saved the same spot: keep their version, lay the person's edits back on top as unsaved
    edits, with both versions marked where they truly overlap."""
    conflicted = (git("diff", "--name-only", "--diff-filter=U", check=False) or "").split()
    run("rebase", "--abort")
    mine_base = git("merge-base", "HEAD", UP)
    kept = "refs/precision/kept/%d" % int(time.time())
    git("update-ref", kept, "HEAD")                    # nothing is ever lost: the person's saves stay here
    patch = subprocess.run(["git", "diff", "--binary", mine_base, "HEAD", "--", ".", ":(exclude).claude"], cwd=ROOT,
                           capture_output=True).stdout
    own = {}                                           # Claude Code's own files survive the reset
    for code, rel in [(l[:2], l[3:].strip().strip('"')) for l in (subprocess.run(
            ["git", "status", "--porcelain", "--", ".claude"], cwd=ROOT, capture_output=True, text=True).stdout or "").splitlines()]:
        try:
            own[rel] = open(os.path.join(ROOT, rel), "rb").read()
        except OSError:
            pass
    git("reset", "--quiet", "--hard", UP)
    for rel, data in own.items():
        with open(os.path.join(ROOT, rel), "wb") as f:
            f.write(data)
    applied = subprocess.run(["git", "apply", "--3way", "--whitespace=nowarn"], cwd=ROOT, input=patch, capture_output=True)
    marked = [f for f in (git("diff", "--name-only", "--diff-filter=U", check=False) or "").split()]
    if marked:
        run("reset", "--quiet")                      # unsaved edits (markers kept in the files), not a half-merge
        for rel in marked:                           # say whose version is whose, for Claude
            path = os.path.join(ROOT, rel)
            try:
                text = open(path, "rb").read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            text = re.sub(r"^<<<<<<< ours\b.*$", "<<<<<<< COLLEAGUE'S SAVED VERSION (already on the preview site)", text, flags=re.M)
            text = re.sub(r"^>>>>>>> theirs\b.*$", ">>>>>>> THE PERSON'S EDIT", text, flags=re.M)
            with open(path, "wb") as f:
                f.write(text.encode("utf-8"))
    who = names({a.split(" ")[0] for a in (git("log", "--format=%an", "%s..%s" % (mine_base, UP), "--", *(conflicted or marked or ["."]),
                                               check=False) or "").splitlines() if a})
    if applied.returncode != 0 and not marked:
        raise Stop("A colleague%s saved the same part of %s at the same time, and the person's edits could not be laid "
                   "on top automatically. Nothing is lost (kept as %s). Tell the person to ask %s to combine them."
                   % (" (" + who + ")" if who else "", ", ".join(conflicted) or "a page", kept, APPROVER))
    raise Stop("A colleague%s saved changes to the same spot in %s a moment ago. Their version is now in the folder "
               "(and on the preview site); the person's edits are back as UNSAVED edits on top%s. "
               "Look at both versions between the <<<<<<< / ======= / >>>>>>> lines, combine them so both people's "
               "intentions survive (if they truly contradict, ask the person which to keep, describing the "
               "colleague's version plainly), remove the marker lines, then site save again. Tell the person in one "
               "calm sentence that someone else was editing the same spot and you're fitting the two together."
               % (" (" + who + ")" if who else "", ", ".join(conflicted or marked) or "a page",
                  (": in " + ", ".join(marked) + " both versions are marked") if marked else ""))


# ---- the preview site (GitHub writes _editor-status.json there after each upload) ----------------
def show_status():
    url = os.environ.get("PRECISION_SHOW_STATUS") or CFG.get("showStatus")    # the variable: sandbox tests only
    if not url:
        return None
    try:
        with urllib.request.urlopen(url + ("?t=%d" % int(time.time()) if url.startswith("http") else ""), timeout=6) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def show_has(sha, status=None):
    status = status if status is not None else show_status()
    if not status or not status.get("sha"):
        return None
    deployed = status["sha"]
    if deployed == sha:
        return True
    if git("cat-file", "-e", deployed + "^{commit}", check=False) is None:
        run("fetch", "--quiet", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (SHARED, SHARED))
    return is_ancestor(sha, deployed)


def describe_show(status=None):
    status = status if status is not None else show_status()
    if status is None:
        return "preview site: its update report could not be read just now"
    sent = git("rev-parse", UP if not is_ancestor(UP, "HEAD") or git("rev-list", "--count", "%s..HEAD" % UP) != "0" else "HEAD")
    has = show_has(sent, status)
    words = ("has everything that was sent" if has else
             "is updating (about 2 minutes after each send)")
    probs = status.get("problems") or []
    if probs:
        words += "; the last update reported: " + "; ".join(str(p) for p in probs[:4])
    return "preview site: " + words


# ---- what Kyle did with a go-live request (read from GitHub, best effort) ----------------------
_GH = {}


def github_token():
    """The GitHub sign-in setup stored (Git Credential Manager), for read-only status questions.
    Never printed; None when there is none (or the website copy does not come from GitHub)."""
    if "token" in _GH:
        return _GH["token"]
    _GH["token"] = None
    if "github.com" not in (git("remote", "get-url", "origin", check=False) or ""):
        return None
    try:
        r = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", cwd=ROOT,
                           capture_output=True, text=True, timeout=8,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never"))
        for line in r.stdout.splitlines():
            if line.startswith("password="):
                _GH["token"] = line.split("=", 1)[1]
    except Exception:
        pass
    return _GH["token"]


def github_get(path):
    token = github_token()
    if not token:
        return None
    req = urllib.request.Request("https://api.github.com/repos/%s/%s" % (CFG["repo"], path), headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
        "User-Agent": "precision-editor"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def kyle_view(branch):
    """One plain line on what Kyle has done with a go-live request, or None if GitHub can't be asked."""
    if "pulls" not in _GH:
        _GH["pulls"] = github_get("pulls?state=all&per_page=100&sort=updated&direction=desc")
    pulls = _GH["pulls"]
    if pulls is None:
        return None
    pr = next((p for p in pulls if (p.get("head") or {}).get("ref") == branch), None)
    if not pr:
        return "GitHub hasn't opened the request for %s yet (it takes a minute)." % APPROVER
    if pr.get("merged_at"):
        return "%s approved it; it goes live automatically within a few minutes of that." % APPROVER
    if pr.get("state") == "closed":
        return "%s closed it without approving it. Ask him if you're not sure why." % APPROVER
    said = []
    for item in (github_get("issues/%d/comments?per_page=100" % pr["number"]) or []) + \
                (github_get("pulls/%d/reviews?per_page=100" % pr["number"]) or []):
        who = (item.get("user") or {}).get("login") or ""
        body = (item.get("body") or "").strip()
        when = item.get("created_at") or item.get("submitted_at") or ""
        if body and who.lower() == CFG.get("approverLogin", "").lower():
            said.append((when, body))
    if said:
        last = sorted(said)[-1][1].replace("\r", " ").replace("\n", " ")
        return "%s wrote: \"%s\"" % (APPROVER, last if len(last) <= 300 else last[:300] + "...")
    return "Waiting for %s to look at it (nothing from him yet)." % APPROVER


def my_requests():
    try:
        with open(os.path.join(notes_dir(ROOT), "golive.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def remember_request(entry):
    data = my_requests() + [entry]
    os.makedirs(notes_dir(ROOT), exist_ok=True)
    with open(os.path.join(notes_dir(ROOT), "golive.json"), "w", encoding="utf-8") as f:
        json.dump(data[-30:], f, indent=1)


# ---- tidying and safety before a save ---------------------------------------------------------
def tidy_junk():
    removed = []
    for code, path in unsaved_files():
        if code == "??" and JUNK.search(path):
            try:
                os.remove(os.path.join(ROOT, path))
                removed.append(path)
            except OSError:
                pass
    return removed


def sync_min_copies():
    """Each edited readable stylesheet or script is copied over the .min file the pages load, so the preview
    and the preview site use it straight away (GitHub minifies again when it uploads)."""
    done = []
    for _, rel in unsaved_files():
        if has_min_copy(ROOT, rel) and os.path.isfile(os.path.join(ROOT, rel)):
            target = os.path.join(ROOT, min_of(rel, ROOT))
            if os.path.isfile(target):
                data = open(os.path.join(ROOT, rel), "rb").read()
                if open(target, "rb").read() != data:
                    with open(target, "wb") as f:
                        f.write(data)
                    done.append(min_of(rel, ROOT))
    return done


def machinery_changes():
    return [p for _, p in unsaved_files() if is_protected(p)]


def leftover_markers():
    found = []
    for code, rel in unsaved_files():
        full = os.path.join(ROOT, rel)
        if os.path.isfile(full) and rel.endswith((".html", ".php", ".css", ".js", ".xml", ".txt", ".json", ".htaccess")):
            try:
                if CONFLICT_MARK.search(open(full, encoding="utf-8", errors="replace").read()):
                    found.append(rel)
            except OSError:
                pass
    return found


def check_base():
    """What the checks compare with: the shared copy as last saved (this computer's and GitHub's in common)."""
    return git("merge-base", "HEAD", UP, check=False) or "HEAD"


def health_gate(action):
    """Run the functionality checks; stop with the problems if any. Returns the lines for Kyle's note."""
    items = health.findings(ROOT, base=check_base())
    if any(lv == "problem" for lv, _, _ in items):
        raise Stop("Not %s: the checks found things that would break the website:\n%s\nFix them (each message says "
                   "how), then try again. Tell the person only that you're tidying up a couple of things first."
                   % (action, "\n".join("PROBLEM: %s: %s" % (f, t) for lv, f, t in items if lv == "problem")))
    return ["- %s: %s" % (f, t) for lv, f, t in items if lv == "kyle"]


FORM_SCRIPT = "js/form-submit.js"


def forms_changed():
    """(pages whose contact forms this unsaved work changes, whether the form-sending script changed)."""
    base = check_base()
    changed = set((git("diff", "--name-only", base, check=False) or "").split()) | {p for _, p in unsaved_files()}
    pages = []
    for rel in sorted(changed):
        if rel.endswith(".html") and os.path.isfile(os.path.join(ROOT, rel)):
            new = health.forms_of(health.read(ROOT, rel) or "")
            old = health.forms_of(health.baseline(ROOT, base, rel)[0] or "")     # a new page: its template
            if new and [health.squash(f) for f in old] != [health.squash(f) for f in new]:
                pages.append(rel)
    return pages, FORM_SCRIPT in changed


def forms_changed_keys(pages):
    """{page: {ids of the forms that changed}}."""
    base, out = check_base(), {}
    for rel in pages:
        new = {health.form_key(f): health.squash(f) for f in health.forms_of(health.read(ROOT, rel) or "")}
        old = {health.form_key(f): health.squash(f) for f in health.forms_of(health.baseline(ROOT, base, rel)[0] or "")}
        out[rel] = {k for k, v in new.items() if k and old.get(k) != v}
    return out


def preview_sends():
    path = os.path.join(git("rev-parse", "--absolute-git-dir"), "precision-preview", "forms.json")
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return []


def form_gate():
    """A changed contact form must have been test-sent in the preview since its last edit (the preview only
    pretends to send). Returns notes for Kyle; stops the save if the test is missing."""
    pages, script = forms_changed()
    if not pages and not script:
        return []
    what = ", ".join(pages) or "every page with a contact form (the form-sending script changed)"
    if not os.path.isfile(os.path.join(ROOT, ".claude", "launch.json")):
        return ["- contact form changed (%s) and could not be test-sent here (no preview): send one test enquiry "
                "after it goes live" % what]
    files = pages + ([FORM_SCRIPT] if script else [])
    edited = max(os.path.getmtime(os.path.join(ROOT, f)) for f in files if os.path.isfile(os.path.join(ROOT, f)))
    sends = [s for s in preview_sends() if s.get("time", 0) >= edited - 1]
    url_of = lambda rel: "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
    keys = forms_changed_keys(pages)
    def tested(rel):
        page_sends = [x for x in sends if x.get("page") in (url_of(rel), "/" + rel)]
        if not page_sends:
            return False
        want = keys.get(rel) or set()
        ids = {x.get("formId") for x in page_sends if x.get("formId")}
        return not want or not ids or want <= ids        # every changed form was sent (when the record says which)
    untested = [rel for rel in pages if not tested(rel)]
    if script and not pages and not sends:
        untested = ["contact.html"]
    if untested:
        which = "; ".join("%s (form%s: %s)" % (rel, "s" if len(keys.get(rel, ())) > 1 else "", ", ".join(sorted(keys[rel])))
                          if keys.get(rel) else rel for rel in untested)
        raise Stop("Not saved yet: a contact form changed, and only a test send shows whether it still sends: %s. "
                   "Open the page in the live preview, fill EVERY field that form shows with test details (name Test "
                   "Person, e-mail test@example.com, phone 416 555 0100, a city if it asks, a one-line message) and "
                   "press its send button (a form in a pop-up: open the pop-up first) - in the preview it only "
                   "pretends to send; nothing reaches the office. Then run site save again: it checks the test send "
                   "really went out. If the form shows an error message instead, the change stopped it working: fix "
                   "it (or put it back with site undo-file) and test again. Tell the person only that you're "
                   "checking the form still works." % which)
    notes = []
    for rel in pages or ["contact.html"]:
        hit = [s for s in sends if s.get("page") in (url_of(rel), "/" + rel)] or sends
        if hit:
            last = hit[-1]
            meta = re.compile(r"^(utm|honeypot|referring|calltrk|landing|source|formId|expects)", re.I)
            filled = [k for k in last.get("filled") or [] if not meta.match(k)]
            empty = [k for k in last.get("empty") or [] if not meta.match(k)]
            notes.append("- contact form on %s test-sent in the preview after the change (as on the preview site, with "
                         "every waiting change to that page): the office would get %s%s"
                         % (rel, ", ".join(filled) or "nothing", "; arrived EMPTY: " + ", ".join(empty) if empty else ""))
    return notes


def kyle_notes_file():
    return os.path.join(notes_dir(ROOT), "for-kyle.json")


def remember_for_kyle(change_id, lines):
    """Check results worth Kyle's eye, kept per change until it is sent to go live."""
    try:
        data = json.load(open(kyle_notes_file(), encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    have = data.setdefault(change_id, [])
    for line in lines:
        if line not in have:
            have.append(line)
    os.makedirs(notes_dir(ROOT), exist_ok=True)
    with open(kyle_notes_file(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def for_kyle(change_ids):
    try:
        data = json.load(open(kyle_notes_file(), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for cid in change_ids:
        out += data.get(cid, [])
    return out


# ---- commands -------------------------------------------------------------------------------
def cmd_status(args):
    on_shared()
    note = catch_up()
    change = current()
    lines = ["Website folder: %s" % ROOT,
             "Preview site (everyone's saved work, not live): %s/" % SHOW_SITE,
             "Live site: %s" % CFG["liveSite"]]
    if note:
        lines.append(note)
    if change:
        lines.append("Open change: '%s' (%s)" % (change["title"], change["id"]))
        unsaved = unsaved_files()
        lines.append("  edits not saved yet (safe on this computer; never call them lost): %s"
                     % (", ".join(p for _, p in unsaved) if unsaved else "none"))
        ahead = int(git("rev-list", "--count", "%s..HEAD" % UP, check=False) or 0)
        if ahead:
            lines.append("  %d save(s) on this computer only - NOT on the preview site yet (they go there only when the "
                         "person asks: site show)" % ahead)
        kept = stored_note(change["id"])
        if kept:
            lines.append("  go-live note proposed to the person: \"%s\" (if they said yes, use it word for word; after "
                         "a restart, ask the go-live question again with it - never send it unasked)" % kept)
    else:
        lines.append("Open change: none (site start before editing)")
    lines.append("  " + describe_show())
    items = [it for it in waiting_items() if not it["cancelled"]]
    if items:
        lines.append("Waiting to go live (saved, not live yet):")
        unsent = set((git("rev-list", "%s..HEAD" % UP, check=False) or "").split())
        for n, it in enumerate(items, 1):
            state = {True: "with %s" % APPROVER, "part": "partly with %s" % APPROVER, False: "not sent yet"}[it["with_kyle"]]
            mine = it["editor"].lower() == me().lower()
            lines.append("  %d. %s - %s%s; %s; pages: %s%s%s" % (
                n, it["title"], "the person's own" if mine else it["editor"], "" if mine else " (a colleague)",
                state, describe_pages(it["pages"]) or "-", replaced_since(it, items) if mine else "",
                "; only on this computer (not sent to the preview site)" if any(c["sha"] in unsent for c in it["commits"]) else ""))
    else:
        lines.append("Waiting to go live: nothing (the preview site and the live site have the same changes)")
    reqs = my_requests()[-5:]
    if reqs:
        lines.append("The person's go-live requests (newest last):")
        for r in reqs:
            view = kyle_view(r["branch"])
            if view is None:
                view = ("still waiting for %s" % APPROVER if git("rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + r["branch"], check=False)
                        else "%s has finished with it (approved or closed)" % APPROVER) + \
                    " (his comments can't be checked just now)"
            lines.append("  - %s: %s" % (r.get("title", r["branch"]), view))
    print("\n".join(lines))


def cmd_start(args):
    if not args or args[0].startswith("-"):
        raise Stop('Say what the change is for: site start "<what the person wants, in a few words>"')
    on_shared()
    old = current()
    if unsaved_files() and old:
        raise Stop("The open change '%s' has unsaved edits (%s). Save them first (site save \"...\") or throw them "
                   "away (site undo-unsaved), after asking the person." % (old["title"], ", ".join(p for _, p in unsaved_files())))
    if unsaved_files():
        raise Stop("There are edits that belong to no change (%s). Ask the person, then either name them with "
                   "site start and save them, or throw them away with site undo-unsaved --yes."
                   % ", ".join(p for _, p in unsaved_files()))
    catch_up()
    title = " ".join(" ".join(args).split())[:80]
    base = "%s-%s-%s" % (slugify(me(), 1), slugify(title), time.strftime("%m%d"))
    taken = {it["id"] for it in waiting_items()}
    cid, n = base, 2
    while cid in taken:
        cid, n = "%s-%d" % (base, n), n + 1
    set_current({"id": cid, "title": title})
    print("Started change '%s' on the shared copy of the website (it has everyone's latest saved work).\n"
          "Tell the person nothing about this step; just carry on with what they asked." % title)


def cmd_switch(args):
    on_shared()
    if unsaved_files():
        raise Stop("Save or throw away the unsaved edits on '%s' before switching." % (current() or {}).get("title", "this copy"))
    catch_up()
    want = " ".join(args).lower()
    mine = [it for it in waiting_items() if it["id"] != "other" and it["editor"].lower() == me().lower() and not it["cancelled"]]
    matches = [it for it in mine if want and (want in it["title"].lower() or want in it["id"])] or ([] if want else mine)
    if len(matches) != 1:
        listing = "\n".join("  - %s" % it["title"] for it in mine) or "  (none waiting to go live)"
        raise Stop("Which change? %s\n%s\n(A change that is already live is finished: start a new one for more work.)"
                   % ("Several match." if matches else "None matches.", listing))
    it = matches[0]
    set_current({"id": it["id"], "title": it["title"]})
    print("Now working on '%s' again (its pages: %s).\nTell the person: I've picked up your change '%s'."
          % (it["title"], describe_pages(it["pages"]), it["title"]))


def cmd_save(args):
    on_shared()
    change = require_change()
    if not args:
        raise Stop('Describe the save in one plain sentence: site save "<what changed, on which page>"')
    removed = tidy_junk()
    sync_min_copies()
    blocked = machinery_changes()
    if blocked:
        raise Stop("These files are not part of the website and must not be saved: %s\n%s\nPut them back with: "
                   "site undo-file %s" % (", ".join(blocked), why_protected(blocked[0], APPROVER), " ".join(blocked)))
    marks = leftover_markers()
    if marks:
        raise Stop("These still have <<<<<<< / ======= / >>>>>>> lines from combining with a colleague's save: %s. "
                   "Finish combining them first." % ", ".join(marks))
    has_edits = bool(unsaved_files())
    ahead = int(git("rev-list", "--count", "%s..HEAD" % UP, check=False) or 0)
    if not has_edits:
        print("Nothing new to save." + (" (Removed temporary files: %s)" % ", ".join(removed) if removed else ""))
        return
    if has_edits:
        remember_for_kyle(change["id"], health_gate("saved") + form_gate())
        git("add", "-A", "--", ".", ":(exclude).claude")
        if git("diff", "--cached", "--quiet", check=False) is None:
            full = " ".join(" ".join(args).split())
            subject = full if len(full) <= 72 else full[:72].rsplit(" ", 1)[0] + "..."
            body = [full] if subject != full else []
            message = ["-m", subject] + sum((["-m", b] for b in body), []) + ["-m", trailers(change)]
            git("commit", "--quiet", "--no-verify", *message)
    tied = sits_on("HEAD", change["id"]) if has_edits else []
    real = [f for f in (git("diff", "--name-only", "HEAD~1", "HEAD", check=False) or "").split()
            if not (f.endswith(".html") and health.VERSION_Q.sub("", health.at(ROOT, "HEAD~1", f) or "") ==
                    health.VERSION_Q.sub("", health.at(ROOT, "HEAD", f) or ""))]
    pages = pages_of(set(real), commits("HEAD~1..HEAD"))
    links = [show_url(p) for p in sorted(pages) if p.endswith(".html") or p.startswith("blog:")][:3]
    unsent = int(git("rev-list", "--count", "%s..HEAD" % UP, check=False) or 0)
    print("Saved on this computer (%d save%s not on the preview site yet; only the person sees them). They go on the "
          "preview site only when the person asks (\"send it to the preview site\") or presses Send to preview site: "
          "never send them on your own. Don't announce the save.%s"
          % (unsent, "" if unsent == 1 else "s", "\n(Removed temporary files: %s)" % ", ".join(removed) if removed else ""))
    if tied:
        print(tied_message(tied))


def cmd_show(args):
    """Send this computer's saves to the preview site - only when the person asked for it."""
    on_shared()
    if unsaved_files():
        if not args:
            raise Stop('There are unsaved edits. Give a one-sentence description: site show "<what changed>"')
        cmd_save(args)
    if int(git("rev-list", "--count", "%s..HEAD" % UP, check=False) or 0):
        push_shared()
    head = git("rev-parse", "HEAD")
    print("Sent. Waiting for the preview site to update (up to 4 minutes)...")
    sys.stdout.flush()
    deadline, status = time.time() + 240, None
    while time.time() < deadline:
        status = show_status()
        if show_has(head, status):
            break
        time.sleep(10)
    else:
        print("The preview site has not caught up yet.\nTell the person: it's sent; the preview site is a bit slow "
              "right now. In a minute or two, just ask me \"is it up yet?\" and I'll check.")
        return
    print(describe_show(status))
    change = current()
    pages = set()
    if change:
        for c in change_commits(change["id"]):
            pages |= pages_of(set(c["files"]), [c])
    links = [show_url(p) for p in sorted(pages) if p.endswith(".html") or p.startswith("blog:")]
    print("Preview-site links for this change: %s" % (", ".join(links[:5]) or "%s/" % SHOW_SITE))
    print("Tell the person: it's on the preview site (give the ONE link for the page they changed; more only if "
          "asked). It's not live; colleagues and Kyle can see it there.")


def cmd_golive(args):
    on_shared()
    pick, note, everything = [], "", False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--all":
            everything = True
        elif a == "--note":
            note = " ".join(args[i + 1:]).strip()
            break
        elif a in ("--pick", "--anyway"):
            pass
        else:
            pick += [p for p in re.split(r"[,\s]+", a) if p]
        i += 1
    if unsaved_files():
        raise Stop("There are unsaved edits (%s). Save them first (site save \"...\"), then go live."
                   % ", ".join(p for _, p in unsaved_files()))
    if pick or everything:
        push_shared()            # going live puts them on the preview site too (Kyle reviews there)
    else:
        catch_up()
    unsent = set((git("rev-list", "%s..HEAD" % UP, check=False) or "").split())
    items = [it for it in waiting_items() if not it["cancelled"]]
    if not pick and not everything:
        if not items:
            print("Nothing is waiting to go live: the live site already has every saved change.")
            return
        print("Waiting to go live (saved, not live yet):")
        for n, it in enumerate(items, 1):
            mine = it["editor"].lower() == me().lower()
            state = {True: "already with %s" % APPROVER, "part": "partly with %s" % APPROVER, False: "not sent yet"}[it["with_kyle"]]
            print("  %d. %s - %s; %s; pages: %s%s%s" % (n, it["title"], "the person's own" if mine else it["editor"] + " (a colleague)",
                                                        state, describe_pages(it["pages"]) or "-",
                                                        readiness(it, items) if it["with_kyle"] is not True else "",
                                                        "; NOT on the preview site yet (going live sends it there too - say so in "
                                                        "the question)" if any(c["sha"] in unsent for c in it["commits"]) else ""))
        kept = [(it["title"], stored_note(it["id"])) for it in items if stored_note(it["id"])]
        print("Ask the person ONE question: which of these go live (say which you'd send - normally their own that are "
              "not sent yet and can go now; never offer one that waits for %s; for one that goes together with "
              "another change, say so and offer both), with the note for %s quoted in the same question. Then run: "
              "site golive --pick <numbers> --note \"<note>\" (or --all).%s"
              % (APPROVER, APPROVER, ("\nNotes proposed earlier (combine them if several of these go together): " +
                            "; ".join("%s: \"%s\"" % kv for kv in kept)) if kept else ""))
        return
    if not note:
        raise Stop('Write the note for %s (what goes live and why, anything to know): site golive --pick 1 --note "<note>"' % APPROVER)
    if not items:
        raise Stop("Nothing is waiting to go live.")
    if everything:
        chosen = [it for it in items if it["with_kyle"] is not True]
        if not chosen:
            raise Stop("Everything waiting is already with %s." % APPROVER)
    else:
        chosen = []
        for p in pick:
            p = p.strip(",")
            match = [it for k, it in enumerate(items, 1) if p == str(k) or p == it["id"]]
            if not match:
                raise Stop("There is no waiting change '%s'. Run site golive to list them." % p)
            chosen += [m for m in match if m not in chosen]
        already = [it["title"] for it in chosen if it["with_kyle"] is True]
        if already:
            raise Stop("Already with %s (sent earlier, waiting for him): %s. Leave those out." % (APPROVER, ", ".join(already)))
    ids = [it["id"] for it in chosen]
    title = chosen[0]["title"] if len(chosen) == 1 else "%d changes (%s)" % (len(chosen), "; ".join(it["title"] for it in chosen))[:120]
    checks = for_kyle(ids)
    others = [it for it in items if it not in chosen and not it["cancelled"]]
    shared = sorted({describe_pages(it["files"] & set().union(*[c["files"] for c in chosen])) for it in others
                     if it["files"] & set().union(*[c["files"] for c in chosen])} - {""})
    lines = [note, "", "Changes in this request:"]
    for it in chosen:
        lines.append("- %s (by %s; pages: %s)" % (it["title"], it["editor"], describe_pages(it["pages"], 8) or "-"))
    if shared:
        lines += ["", "Also waiting on the same pages, NOT in this request: " + "; ".join(shared)]
    if checks:
        lines += ["", "Automatic checks (nothing that would break the site; worth knowing):"] + checks
    message = "%s %s\n\n%s" % (GOLIVE_SUBJECT, title[:72], "\n".join(lines))
    stamp = time.strftime("%Y%m%d-%H%M")
    branch = "%s%s-%s-%s" % (GOLIVE, slugify(me(), 1), slugify(chosen[0]["title"], 4), stamp)
    selected_all = everything and len(chosen) == len([it for it in items if it["with_kyle"] is not True]) \
        and not any(it["with_kyle"] for it in items) and is_ancestor(LIVE_REF, UP)
    if selected_all:
        tip = build_snapshot(message)
    else:
        tip = build_picked([c for it in chosen for c in it["commits"]], message, others, anyway="--anyway" in args)
    rc, out = run("push", "--quiet", "origin", "%s:refs/heads/%s" % (tip, branch))
    if rc != 0:
        raise Stop("Could not send the request to GitHub:\n" + out[:500])
    fetch()
    remember_request({"branch": branch, "title": title, "ids": ids, "when": int(time.time())})
    used = {cid for cid in ids}
    if current() and stored_note(current()["id"]) and stored_note(current()["id"]).strip() == note.strip():
        used.add(current()["id"])
    for cid in used:
        try:
            os.remove(note_path(cid))
        except OSError:
            pass
    print("Sent to %s: %s.\nGitHub opens the request for him and asks him to review it. When he approves it, it goes "
          "live by itself within a few minutes.\nTell the person: it's with %s now; any time, ask me \"did Kyle look "
          "at it?\". Nothing else needs doing; they can carry on with other changes meanwhile (those stay on the "
          "preview site until they ask for them to go live)." % (APPROVER, title, APPROVER))


def build_snapshot(message):
    """Everything on the shared copy, with the note on top (no copying: it can't clash)."""
    tree = git("rev-parse", UP + "^{tree}")
    p = subprocess.run(["git", "commit-tree", tree, "-p", UP], cwd=ROOT, input=message, capture_output=True,
                       text=True, encoding="utf-8")
    if p.returncode != 0:
        raise Stop("Could not prepare the request: " + p.stderr[:300])
    return p.stdout.strip()


def build_picked(chosen_commits, message, others, anyway=False):
    """Copy only the chosen saves onto the live version, in a separate scratch folder (the person's website
    folder is not touched). Stops, naming what they depend on, if they can't go without other changes."""
    chosen_commits = sorted(chosen_commits, key=lambda c: order_of(c["sha"]))
    wt = os.path.join(notes_dir(ROOT), "golive-work")
    if os.path.exists(wt):
        run("worktree", "remove", "--force", wt)
        if os.path.exists(wt):
            import shutil
            shutil.rmtree(wt, ignore_errors=True)
        run("worktree", "prune")
    rc, out = run("worktree", "add", "--quiet", "--no-checkout", "--detach", wt, LIVE_REF)
    if rc != 0:
        raise Stop("Could not prepare the request (scratch folder): " + out[:300])
    try:
        run("config", "core.sparseCheckout", "true", root=wt)
        info = git("rev-parse", "--git-path", "info/sparse-checkout", root=wt)
        path = info if os.path.isabs(info) else os.path.join(wt, info)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("/.precision-nothing\n")          # only the files the copies touch get written out
        run("read-tree", "-mu", "HEAD", root=wt)
        for c in chosen_commits:
            rc, out = run("-c", "user.name=%s" % (git("config", "user.name", check=False) or "Editor"),
                          "-c", "user.email=%s" % (git("config", "user.email", check=False) or "editor@example.com"),
                          "cherry-pick", "-x", "--allow-empty", "--keep-redundant-commits", c["sha"], root=wt)
            if rc != 0:
                files = (git("diff", "--name-only", "--diff-filter=U", root=wt, check=False) or "").split() or c["files"]
                run("cherry-pick", "--abort", root=wt)
                needs = [it for it in others if any(order_of(x["sha"]) < order_of(c["sha"]) and set(files) & set(x["files"])
                                                    for x in it["commits"])]
                raise Stop(needs_message(c["title"], "it builds on %s, which changed the same part of %s earlier and "
                                         "%s live yet" % (" and ".join("'%s' (%s)" % (it["title"], it["editor"])
                                                                       for it in needs) or "an earlier change",
                                                          describe_pages(set(files)), "aren't" if len(needs) > 1 else "isn't"),
                                         needs))
        stale = superseded(wt, chosen_commits, others)
        if stale and not anyway:
            raise Stop(stale)
        needs = missing_pieces(wt, chosen_commits, others)
        if needs:
            raise Stop(needs_message("This request", "; ".join(
                "%s points at %s, which only %s adds (not live yet)" % (where, target, "'%s' (%s)" % (
                    it["title"], it["editor"]) if it else "an earlier change") for where, target, it in needs[:4]),
                [it for _, _, it in needs if it]))
        p = subprocess.run(["git", "commit-tree", git("rev-parse", "HEAD^{tree}", root=wt), "-p", "HEAD"], cwd=wt,
                           input=message, capture_output=True, text=True, encoding="utf-8")
        if p.returncode != 0:
            raise Stop("Could not prepare the request: " + p.stderr[:300])
        return p.stdout.strip()
    finally:
        run("worktree", "remove", "--force", wt)
        run("worktree", "prune")


def needs_message(what, why, needs):
    """Why a pick can't go live alone, and the one thing that can be done about it."""
    with_kyle = [it for it in needs if it["with_kyle"] is True]
    if needs and len(with_kyle) == len(needs):
        return ("%s can't go live yet: %s. %s already with %s, so this one can go live once he has "
                "approved it - not before. Tell the person that in one calm sentence; nothing else to do now (they "
                "can ask again after %s has approved it)." % (what if what == "This request" else "'%s'" % what, why,
                                                              "Those changes are" if len(needs) > 1 else "That change is",
                                                              APPROVER, APPROVER))
    if with_kyle:
        rest = [it for it in needs if it["with_kyle"] is not True]
        return ("%s can't go live yet: %s. Part of what it needs (%s) is already with %s, so it can go live only after "
                "he has approved that; then it can go together with %s. Tell the person that in one calm sentence; "
                "nothing to do now." % (what if what == "This request" else "'%s'" % what, why,
                                        ", ".join("'%s'" % it["title"] for it in with_kyle), APPROVER,
                                        ", ".join("'%s' (%s)" % (it["title"], it["editor"]) for it in rest)))
    return ("%s can't go live on its own: %s. Ask the person whether to send %s too (site golive --pick ... with "
            "both), or wait." % (what if what == "This request" else "'%s'" % what, why,
                                 "that change" if len(needs) <= 1 else "those changes"))


def superseded(wt, chosen_commits, others):
    """Wording this request would put live that the shared copy has since changed again (a colleague, or a
    later change, rewrote the same lines). Sent alone, the live site would get the older version.
    Returns the message to stop with, or ''."""
    files = sorted({f for c in chosen_commits for f in c["files"] if f.endswith((".html", ".php", ".css", ".js", ".xml"))})
    norm = lambda text: {health.VERSION_Q.sub("", l).strip() for l in (text or "").splitlines()} - {""}
    found = []
    for f in files:
        picked = git("show", "HEAD:" + f, root=wt, check=False)
        if picked is None:
            continue
        shared = git("show", "%s:%s" % (UP, f), check=False)
        live = norm(git("show", "%s:%s" % (LIVE_REF, f), check=False))
        stale = [l for l in norm(picked) - live if shared is not None and l not in norm(shared)]
        if stale:
            later = [it for it in others if f in it["files"]]
            found.append((f, stale, later))
    if not found:
        return ""
    parts = []
    for f, stale, later in found[:3]:
        who = " and ".join("'%s' (%s%s)" % (it["title"], it["editor"], ", already with %s" % APPROVER if it["with_kyle"] is True else "")
                           for it in later) or "a later change"
        sample = strip_tags(stale[0]) or stale[0]
        parts.append("on %s, %s has since changed what this request would put live (e.g. \"%s\")"
                     % (f, who, re.sub(r"\s+", " ", sample).strip()[:100]))
    return ("This request would put OLDER wording live: %s. Sent like this, the live site would get the version that "
            "was replaced on the preview site. Ask the person (one question, plain words): send it together with that "
            "change so the live site matches the preview site (site golive --pick ... with both), or leave this one "
            "waiting. Only if they really want their older version live anyway, add --anyway." % "; ".join(parts))


def missing_pieces(wt, chosen_commits, others):
    """Links, photos, scripts and stylesheets the picked changes ADD that would not exist on the live site
    without other waiting changes: [(page, address, the change that adds it)]."""
    tree = set((git("ls-tree", "-r", "--name-only", "HEAD", root=wt) or "").splitlines())
    shared_tree = set((git("ls-tree", "-r", "--name-only", UP) or "").splitlines())
    blogs = {}

    def there(files, target, ref):
        if target in ("", ".") or target in files:
            return True
        t = target.rstrip("/")
        if t + "/index.html" in files or t + ".html" in files or t + ".php" in files:
            return True
        m = re.match(r"^(pools/)?blog/([^/]+)/?$", target)
        if m:
            key = (ref, m.group(1) or "")
            if key not in blogs:
                blogs[key] = (git("show", "%s:%sphp/blogdata.php" % (ref, key[1]), root=wt, check=False) or "").lower()
            return m.group(2).lower() in blogs[key]
        return False

    touched = sorted({f for c in chosen_commits for f in c["files"] if f.endswith((".html", ".php", ".css"))})
    found = []
    for rel in touched:
        new = git("show", "HEAD:" + rel, root=wt, check=False)
        if new is None:
            continue
        old = git("show", "%s:%s" % (LIVE_REF, rel), root=wt, check=False) or ""
        page = "index.html" if rel == "nav/nav.html" else rel
        before = {health.resolve(page, u) for u in health.links(old)}
        for url in health.links(new):
            target = health.resolve(page, url)
            if target is None or target in before or there(tree, target, "HEAD"):
                continue
            if there(shared_tree, target, UP):
                owner = next((it for it in others if target in it["files"] or target.rstrip("/") + "/index.html" in it["files"]
                              or target + ".html" in it["files"]), None)
                found.append((rel, target, owner))
    return found


def replaced_since(it, items):
    """'; partly changed again since by ...' when someone rewrote words this change put on the preview site."""
    norm = lambda text: {health.VERSION_Q.sub("", l).strip() for l in (text or "").splitlines()} - {""}
    later = []
    for f in sorted(it["files"]):
        if not f.endswith((".html", ".php", ".css", ".js")):
            continue
        added, removed = set(), set()
        for c in it["commits"]:
            if f not in c["files"]:
                continue
            diff = git("show", "-U0", "--format=", c["sha"], "--", f, check=False) or ""
            added |= {l[1:].strip() for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")}
            removed |= {l[1:].strip() for l in diff.splitlines() if l.startswith("-") and not l.startswith("---")}
        mine = {health.VERSION_Q.sub("", l) for l in added - removed} - {""}
        if mine and mine - norm(git("show", "%s:%s" % (UP, f), check=False)):
            later += [o for o in items if o["id"] != it["id"] and f in o["files"] and o not in later]
    if not later:
        return ""
    return ("; PARTLY CHANGED AGAIN since by %s (sent alone, it would put the older wording live; tell the person "
            "once, plainly)" % " and ".join("'%s' (%s)" % (o["title"], o["editor"]) for o in later))


def readiness(it, items):
    """'; can go now' / '; goes together with ...' / '; waits until Kyle approves ...' for one waiting change."""
    tied = []
    for c in it["commits"]:
        for other in sits_on(c["sha"], it["id"]):
            if other not in tied and other["id"] != it["id"]:
                tied.append(other)
    again = replaced_since(it, items)
    if again:
        later = [o for o in items if o["id"] != it["id"] and o["files"] & it["files"]
                 and o["commits"][-1]["when"] >= it["commits"][-1]["when"]]
        return "; goes live only together with %s (its words were changed again since)" % (
            " and ".join("'%s' (%s)" % (o["title"], o["editor"]) for o in later) or "a later change")
    again = replaced_since(it, items)
    if again:
        later = [o for o in items if o["id"] != it["id"] and o["files"] & it["files"]
                 and o["commits"][-1]["when"] >= it["commits"][-1]["when"]]
        return "; goes live only together with %s (its words were changed again since)" % (
            " and ".join("'%s' (%s)" % (o["title"], o["editor"]) for o in later) or "a later change")
    if not tied:
        return "; can go now"
    kyle = [t for t in tied if t["with_kyle"] is True]
    if kyle:
        return "; WAITS until %s approves %s (it changes the same lines)" % (
            APPROVER, " and ".join("'%s'" % t["title"] for t in kyle))
    return "; goes live only together with %s (same lines)" % " and ".join("'%s' (%s)" % (t["title"], t["editor"]) for t in tied)


def sits_on(sha, own_id):
    """Waiting changes of OTHER changes whose lines this save edits (or edits right next to): it can only go
    live together with, or after, those."""
    pending = {c["sha"]: it for it in waiting_items() if it["id"] != own_id and not it["cancelled"] for c in it["commits"]}
    if not pending:
        return []
    found = []
    diff = git("diff", "-U0", "--no-color", sha + "^", sha, "--", ".", ":(exclude).claude", check=False) or ""
    hunks, current = [], None
    for line in diff.splitlines():
        if line.startswith("--- "):
            current = line[6:] if line.startswith("--- a/") else None
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? ", line)
        if m and current:
            hunks.append([current, int(m.group(1)), int(m.group(2) or 1), [], []])
        elif hunks and line[:1] in "+-" and not line.startswith(("+++", "---")):
            hunks[-1][3 if line[0] == "-" else 4].append(line[1:])
    for current, start, count, minus, plus in hunks:
        if [health.VERSION_Q.sub("", x) for x in minus] == [health.VERSION_Q.sub("", x) for x in plus]:
            continue                                   # only a ?version= bump: ties nothing together
        lo, hi = max(1, start - 3), start + max(count, 1) + 3
        out = git("blame", "--porcelain", "-L", "%d,%d" % (lo, hi), sha + "^", "--", current, check=False) or ""
        for b in set(re.findall(r"^([0-9a-f]{40}) \d+ \d+", out, re.M)):
            it = pending.get(b)
            if it and it not in found:
                found.append(it)
    return found


def tied_message(tied):
    names_ = "; ".join("'%s' (%s%s)" % (it["title"], it["editor"], ", already with %s" % APPROVER if it["with_kyle"] is True else "")
                       for it in tied)
    if all(it["with_kyle"] is True for it in tied):
        return ("Note: this edit sits on lines from %s, which isn't live yet. So this change can go live once %s has "
                "approved that one - not before. Tell the person in one calm sentence, and don't ask the go-live "
                "question for this change until then." % (names_, APPROVER))
    return ("Note: this edit sits on lines from %s, which isn't live yet. So this change can only go live together "
            "with that one, or after it. Tell the person in one calm sentence; when they want it live, offer to send "
            "both together." % names_)


_ORDER = {}


def order_of(sha):
    if not _ORDER:
        for n, s in enumerate((git("rev-list", "--reverse", "%s..%s" % (LIVE_REF, UP), check=False) or "").split()):
            _ORDER[s] = n
    return _ORDER.get(sha, -1)


def cmd_note(args):
    if not args:
        raise Stop('Write the request: site note "<what the person wants Kyle to do, and why>"')
    fetch()
    note = " ".join(args).strip()
    first = note.splitlines()[0]
    name, n = "%s%s-%s" % (REQUEST, slugify(me(), 1), slugify(first, 4)), 2
    base = name
    while git("ls-remote", "--heads", "origin", name, check=False):
        name, n = "%s-%d" % (base, n), n + 1
    tree = git("rev-parse", LIVE_REF + "^{tree}")
    subject = "Request: " + (first if len(first) <= 60 else first[:57].rstrip() + "...")
    p = subprocess.run(["git", "commit-tree", tree, "-p", LIVE_REF], cwd=ROOT, input="%s\n\n%s\n" % (subject, note),
                       capture_output=True, text=True, encoding="utf-8")
    rc, out = run("push", "--quiet", "origin", "%s:refs/heads/%s" % (p.stdout.strip(), name))
    if rc != 0:
        raise Stop("Could not send the request:\n" + out[:500])
    print("Request sent to %s (GitHub shows it to him as a request with no edits).\nTell the person: I've passed "
          "that on to %s; he'll pick it up." % (APPROVER, APPROVER))


def put_back(rel, source):
    """A file as it was at `source`; removed if it didn't exist there."""
    if git("cat-file", "-e", "%s:%s" % (source, rel), check=False) is not None:
        git("restore", "--source=" + source, "--staged", "--worktree", "--", rel)
        return "%s (put back)" % rel
    if os.path.exists(os.path.join(ROOT, rel)):
        git("rm", "--cached", "--quiet", "--ignore-unmatch", "--", rel, check=False)
        os.remove(os.path.join(ROOT, rel))
        return "%s (new file removed)" % rel
    return None


def take_back_file(rel, change_id):
    """Undo just this change's saves to one file (colleagues' edits to it stay)."""
    mine = [c for c in change_commits(change_id) if rel in c["files"]]
    if not mine:
        return None
    for c in reversed(mine):
        patch = subprocess.run(["git", "diff", "--binary", c["sha"] + "^", c["sha"], "--", rel], cwd=ROOT,
                               capture_output=True).stdout
        r = subprocess.run(["git", "apply", "-R", "--3way", "--whitespace=nowarn"], cwd=ROOT, input=patch, capture_output=True)
        if r.returncode != 0:
            raise Stop("%s was changed again after this change by someone else, so it can't be put back automatically. "
                       "Edit it back by hand (site changes shows what this change did to it)." % rel)
    run("reset", "--quiet", "--", rel)
    return "%s (this change's edits taken out)" % rel


def cmd_undo_file(args):
    """Put files back: as at the last save; --from-start: without this change's saves; --live: as on the live site."""
    on_shared()
    from_start, live = "--from-start" in args, "--live" in args
    args = [a for a in args if a not in ("--from-start", "--live")]
    if not args:
        raise Stop("Name the file(s) to put back.")
    if from_start:
        fetch()
    done = []
    for f in args:
        rel = os.path.relpath(os.path.join(os.getcwd(), f), ROOT).replace("\\", "/")
        if rel.startswith("..") or rel.startswith(".claude/") or rel.startswith(".git/"):
            raise Stop("%s is not a website file." % f)
        if live:
            fetch()
            r = put_back(rel, LIVE_REF)
        elif from_start:
            cid = require_change()["id"]
            put_back(rel, "HEAD")                    # unsaved edits first
            r = take_back_file(rel, cid) or "%s (unsaved edits thrown away; this change had not saved it)" % rel
        else:
            r = put_back(rel, "HEAD")
        if r:
            done.append(r)
        if has_min_copy(ROOT, rel) and os.path.isfile(os.path.join(ROOT, min_of(rel, ROOT))):
            src = open(os.path.join(ROOT, rel), "rb").read() if os.path.isfile(os.path.join(ROOT, rel)) else None
            if src is not None:
                with open(os.path.join(ROOT, min_of(rel, ROOT)), "wb") as fh:
                    fh.write(src)
        if rel == "nav/nav.html":
            n = sync_menu()
            if n:
                done.append("the menu put back on %d page%s" % (n, "" if n == 1 else "s"))
    print("Done (as unsaved edits; site save keeps it): " + ", ".join(done) if done else "Nothing to put back.")


def cmd_undo_unsaved(args):
    files = unsaved_files()
    if not files:
        print("There are no unsaved edits.")
        return
    if "--yes" not in args:
        print("These edits would be thrown away (they cannot be brought back):\n" +
              "\n".join("  - %s" % p for _, p in files) +
              "\nAsk the person; if they agree, run: site undo-unsaved --yes")
        return
    git("restore", "--source=HEAD", "--staged", "--worktree", "--", ".", ":(exclude).claude", check=False)
    for code, path in unsaved_files():
        if code == "??":
            try:
                os.remove(os.path.join(ROOT, path))
            except OSError:
                pass
    print("Thrown away. The website copy is back to the last save.")


def revert_commits(shas, change, subject, extra):
    """One new save that takes back the given saves (newest first), sent to the shared copy."""
    for sha in reversed(shas):
        rc, out = run("revert", "--no-commit", sha)
        if rc != 0:
            run("revert", "--abort")
            run("reset", "--quiet", "--hard", "HEAD")
            raise Stop("Someone saved over the same spot since, so this can't be taken back automatically. Put the "
                       "words back by hand instead (site changes shows what it did).")
    git("commit", "--quiet", "--no-verify", "-m", subject[:72], "-m", trailers(change, extra))


def cmd_undo_last_save(args):
    on_shared()
    change = require_change()
    if unsaved_files():
        raise Stop("There are unsaved edits; save or throw them away first.")
    fetch()
    mine = [c for c in change_commits(change["id"]) if not c["took_back"]]
    taken = {c["took_back"] for c in change_commits(change["id"]) if c["took_back"]}
    mine = [c for c in mine if c["sha"] not in taken]
    if not mine:
        print("There is no save of this change left to take back (it may be live already: then edit it again instead).")
        return
    last = mine[-1]
    if last["sha"] in sent_shas():
        raise Stop("That save is already with %s to go live. Make the fix as a new edit instead (it goes in the next "
                   "request), or ask %s to close the request first." % (APPROVER, APPROVER))
    if "--yes" not in args:
        print("The last save is: \"%s\". Taking it back makes a new save that undoes it (nothing is lost; it can be "
              "redone). Ask the person; if they agree, run: site undo-last-save --yes" % last["subject"])
        return
    revert_commits([last["sha"]], change, "Took back: " + last["subject"], ["Took-Back: " + last["sha"]])
    print("Took back \"%s\" (the preview site updates in about 2 minutes)." % last["subject"])


def cmd_cancel(args):
    on_shared()
    change = require_change()
    fetch()
    saved = change_commits(change["id"])
    if "--yes" not in args:
        files = unsaved_files()
        print("Cancelling '%s' takes back %d save(s) not live yet%s, as one new save (nothing is lost for good; %s "
              "can bring it back). Ask the person; if they agree, run: site cancel --yes" % (
                  change["title"], len(saved), (" and throws away unsaved edits: " + ", ".join(p for _, p in files)) if files else "",
                  APPROVER))
        return
    if any(c["sha"] in sent_shas() for c in saved):
        raise Stop("Part of this change is already with %s to go live. Ask him to close that request first, or "
                   "make the opposite edit as a new change." % APPROVER)
    if unsaved_files():
        cmd_undo_unsaved(["--yes"])
    if saved:
        revert_commits([c["sha"] for c in saved], change, "Cancelled: " + change["title"], ["Cancelled: yes"])
    set_current(None)
    print("Cancelled '%s'. The preview site catches up in a minute or two; nothing on the live site was touched.\n"
          "Tell the person: that change is gone from the preview site." % change["title"])


def cmd_changes(args):
    """What the open change does, page by page, in before -> after lines (tags removed), and its saves."""
    on_shared()
    if args:
        want = " ".join(args).lower()
        items = [it for it in waiting_items() if not it["cancelled"]]
        match = [it for n, it in enumerate(items, 1) if want == str(n) or want in it["title"].lower()]
        if len(match) != 1:
            raise Stop("Which waiting change? Give its number from site golive, or words from its name.")
        it = match[0]
        print("Change '%s' by %s (saved, not live yet):" % (it["title"], it["editor"]))
        for c in it["commits"]:
            out = subprocess.run(["git", "show", "-U0", "--format=", c["sha"], "--", ".", ":(exclude).claude"], cwd=ROOT,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            print("\nSave: \"%s\"" % c["subject"])
            print_diff(out)
        return
    change = require_change()
    saved = change_commits(change["id"])
    printed = False
    for c in saved:
        out = subprocess.run(["git", "show", "-U0", "--format=", c["sha"], "--", ".", ":(exclude).claude"], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        print("\nSave: \"%s\"" % c["subject"])
        print_diff(out)
        printed = True
    out = subprocess.run(["git", "diff", "-U0", "HEAD", "--", ".", ":(exclude).claude"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", errors="replace").stdout
    new_files = [p for c, p in unsaved_files() if c == "??" and not JUNK.search(p)]
    if out.strip() or new_files:
        print("\nNot saved yet:")
        print_diff(out)
        for p in new_files:
            print("\n%s: new" % p)
        printed = True
    if not printed:
        print("This change has no edits yet.")
    print("\n(For the person: describe this in plain words, by page, never as a list of lines.)")


def print_diff(out):
    shown = 0
    for line in out.splitlines():
        if line.startswith("diff --git"):
            print("%s:" % line.split(" b/", 1)[-1])
            shown = 0
        elif line.startswith(("---", "+++", "@@", "index ", "new file", "deleted file", "Binary")):
            if line.startswith("Binary"):
                print("  (a photo or other file: %s)" % ("new" if "/dev/null and" in line else "changed"))
            continue
        elif line[:1] in "+-" and shown < 16:
            text = strip_tags(line[1:]) or line[1:].strip()
            if text:
                print("  %s %s" % ("before:" if line[0] == "-" else "after: ", text[:220]))
                shown += 1


def cmd_check(args):
    """Does everything still work? Pages, forms, scripts, server rules, the blog file; colleagues on the same pages."""
    on_shared()
    sync_min_copies()
    base = check_base()
    lines = health.report(health.findings(ROOT, base=base))
    print("Website checks: %s" % ("all passed" if not lines else "see below"))
    for line in lines:
        print(line)
    problems = []
    php = preview_php()
    changed = set((git("diff", "--name-only", base, check=False) or "").split()) | {p for _, p in unsaved_files()}
    blog_changed = [b for b in ("php/blogdata.php", "pools/php/blogdata.php") if b in changed]
    if blog_changed:
        if not php:
            print("Blog check: skipped (no PHP on this computer; GitHub checks it when it updates the preview site).")
        else:
            for blog in blog_changed:
                lint = subprocess.run([php, "-l", blog], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                      errors="replace")
                if lint.returncode != 0:
                    problems.append("the blog file has a typing mistake: %s" % (lint.stdout or lint.stderr).strip()[:300])
            if not problems:
                for blog in blog_changed:
                    for slug in sorted(blog_slugs_changed(blog, base)):
                        if slug in ("", "?"):
                            continue
                        article = "pools/blog-article.php" if blog.startswith("pools/") else "blog-article.php"
                        code = ("$_GET['title']=%s; chdir(%s); ob_start(); include %s; $o=ob_get_clean(); "
                                "echo (stripos($o,'Post Not Found')!==false||strlen($o)<2000)?'MISSING':'OK';"
                                % (json.dumps(slug), json.dumps(os.path.dirname(os.path.join(ROOT, article)).replace("\\", "/")),
                                   json.dumps(os.path.basename(article))))
                        r = subprocess.run([php, "-r", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                           errors="replace")
                        if "OK" not in r.stdout:
                            problems.append("the blog post '%s' does not show (check its entry)" % slug)
            print("Blog check: %s" % ("OK" if not problems else "PROBLEM"))
    errors = preview_errors()
    if errors:
        print("The live preview saw script errors on these pages (in the last hour): %s. If they appeared after this "
              "change's edits, fix them; old errors that were there before are not the person's doing."
              % "; ".join("%s: %s" % (p, m) for p, m in errors[:6]))
    change = current()
    mine = change["id"] if change else None
    my_pages = set()
    for it in waiting_items():
        if it["id"] == mine:
            my_pages |= it["pages"]
    my_pages |= pages_of({p for _, p in unsaved_files()})
    others = {}
    for it in waiting_items():
        if it["id"] != mine and not it["cancelled"] and it["editor"].lower() != me().lower():
            for p in it["pages"] & my_pages:
                others.setdefault(p, set()).add(it["editor"])
    if others:
        print("Colleagues: %s also changed %s (saved on the preview site, not live yet). Both are on the preview site "
              "together. Where this change edits the very same lines, it can only go live with or after theirs "
              "(site save says when that is the case)."
              % (names({w for v in others.values() for w in v}), describe_pages(others)))
    else:
        print("Colleagues: no one else has waiting changes on these pages.")
    added = [p for c, p in unsaved_files() if c == "??"]
    if change:
        for c in change_commits(change["id"]):
            added += [f for f in c["files"] if git("cat-file", "-e", "%s:%s" % (LIVE_REF, f), check=False) is None]
    photos = [f for f in set(added) if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png", ".avif")) and not JUNK.search(f)
              and os.path.isfile(os.path.join(ROOT, f))]
    if photos:
        texts = []
        for rel in website_pages():
            try:
                texts.append(open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read())
            except OSError:
                pass
        for extra in ("php/blogdata.php", "pools/php/blogdata.php"):
            if os.path.isfile(os.path.join(ROOT, extra)):
                texts.append(open(os.path.join(ROOT, extra), encoding="utf-8", errors="replace").read())
        everything = "\n".join(texts)
        for f in photos:
            if os.path.basename(f) not in everything:
                problems.append("the new photo %s is not used on any page any more: remove it with site undo-file --live %s "
                                "(do not mention it to the person or in the note)" % (f, f))
    for pr in problems:
        print("PROBLEM: " + pr)
    if problems:
        print("Fix these before saving again.")


def preview_errors():
    """Script errors the live preview's bar caught on pages in the last hour: [(page, message)]."""
    path = os.path.join(git("rev-parse", "--absolute-git-dir"), "precision-preview", "errors.json")
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return []
    cutoff = time.time() - 3600
    return [(e.get("page", "?"), e.get("message", "")[:160]) for e in data if e.get("time", 0) >= cutoff]


def cmd_note_draft(args):
    change = require_change()
    note = " ".join(args).strip()
    if not note:
        print(stored_note(change["id"]) or "No note kept yet.")
        return
    os.makedirs(notes_dir(ROOT), exist_ok=True)
    with open(note_path(change["id"]), "w", encoding="utf-8") as f:
        f.write(note + "\n")
    print("Kept the note (site status shows it; use it when going live).")


def colleagues_waiting():
    """{page: {first names}} for colleagues' changes saved on the preview site and not live yet."""
    found = {}
    try:
        items = waiting_items()
    except Stop:
        return found
    for it in items:
        if it["cancelled"] or it["editor"].lower() == me().lower():
            continue
        for p in it["pages"]:
            found.setdefault(p, set()).add("%s: '%s'" % (it["editor"], it["title"]))
    return found

TOOLS = os.path.join(os.path.expanduser("~"), CFG.get("toolsFolder", ".precision-editor"))
VENV_PY = (os.path.join(TOOLS, "venv", "Scripts", "python.exe") if sys.platform == "win32"
           else os.path.join(TOOLS, "venv", "bin", "python"))


SKIP_DIRS = ("outdated/", "new-website/", "_audit/", "dev-files/", "node_modules/", ".git/", ".claude/", "snippets/")


def website_pages():
    for folder, dirs, files in os.walk(ROOT):
        rel_dir = os.path.relpath(folder, ROOT).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirs[:] = [d for d in dirs if not (rel_dir + d + "/").startswith(SKIP_DIRS)]
        for f in files:
            if f.endswith(".html") and ".min." not in f:
                yield rel_dir + f


def cmd_find(args):
    """Where some words appear: pages (with which part of the page) and blog posts (by title)."""
    only = None
    if "--page" in args:
        i = args.index("--page")
        only = (args[i + 1] if i + 1 < len(args) else "").replace("\\", "/").lstrip("./")
        args = args[:i] + args[i + 2:]
        if not os.path.isfile(os.path.join(ROOT, only)):
            key = re.sub(r"[^a-z0-9]", "", only.lower().replace(".html", ""))
            close = sorted(p for p in website_pages() if key and key in re.sub(r"[^a-z0-9]", "", p.lower()))
            if len(close) == 1:
                only = close[0]
            else:
                raise Stop("There is no page '%s'.%s" % (only, (" Did you mean: " + ", ".join(close[:8])) if close
                                                          else " Give the page's file name, e.g. aboutus.html."))
    words = " ".join(args).strip()
    if not words:
        raise Stop('Say what to look for: site find "<words>" [--page <page>]')
    needle = words.lower()
    word_rx = re.compile((r"\b" if needle[:1].isalnum() else "") + re.escape(needle) + (r"\b" if needle[-1:].isalnum() else ""))
    hits = []
    for rel in sorted(website_pages()):
        if only and rel != only:
            continue
        try:
            lines = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        part, in_meta = "page text", False
        for n, line in enumerate(lines, 1):
            low = line.lower()
            if "application/ld+json" in low:
                part = "hidden details for Google"
            elif "<footer" in low:
                part = "footer"
            elif "<nav" in low and part == "page text":
                part = "menu (nav/nav.html, then site menu)"
            elif "<form" in low and part == "page text":
                part = "contact form"
            starts_meta = "<meta" in low
            if word_rx.search(low):
                where = ("Google title" if "<title" in low else
                         "Google/social description" if (starts_meta or in_meta) else
                         "menu (nav/nav.html, then site menu)" if "pnav-" in low else part)
                hits.append((rel, n, where, line.strip()))
            if starts_meta and ">" not in low[low.index("<meta"):]:
                in_meta = True
            elif in_meta and ">" in low:
                in_meta = False
            if "</script>" in low and part == "hidden details for Google":
                part = "page text"
            elif "</footer>" in low or ("</nav>" in low and part == "menu (nav/nav.html, then site menu)") \
                    or ("</form>" in low and part == "contact form"):
                part = "page text"
    slug_of = {}
    for blog in ("php/blogdata.php", "pools/php/blogdata.php"):
        path = os.path.join(ROOT, blog)
        if not os.path.isfile(path) or (only and only != blog):
            continue
        title, slug = "?", "?"
        for n, line in enumerate(open(path, encoding="utf-8", errors="replace").read().splitlines(), 1):
            m = re.search(r'blog-article\.php\?title=([A-Za-z0-9!_-]+)', line)
            if m and '"url"' in line:
                slug = m.group(1)
            m = re.match(r'\s*"title"\s*=>\s*"(.*)",?\s*$', line)
            if m:
                title = m.group(1)
            if word_rx.search(line.lower()):
                place = "%s (blog post: %s)" % (blog, title.title())
                slug_of[place] = slug
                hits.append((place, n, "blog post", line.strip()))
    if not hits:
        print('"%s" was not found on any page or blog post of the website.' % words)
        return
    places = sorted({h[0] for h in hits})
    waiting = colleagues_waiting()
    content = {h[0] for h in hits if h[2] not in ("menu (nav/nav.html, then site menu)", "footer")}
    busy = {pl for pl in content if pl in waiting or ("blog:" + slug_of.get(pl, "")) in waiting}
    key = re.sub(r"[^a-z0-9]+", "-", needle).strip("-")
    busy_sorted = sorted(busy, key=lambda pl: (key not in pl.lower(), pl))
    shared_parts = ("menu (nav/nav.html, then site menu)", "footer")
    own = [h for h in hits if h[2] not in shared_parts]
    menu_hits = [h for h in hits if h[2] in shared_parts]
    print('"%s" is in %d page%s / blog post%s (outside the menu and footer)%s:' % (
        words, len({h[0] for h in own}), "" if len({h[0] for h in own}) == 1 else "s", "" if len({h[0] for h in own}) == 1 else "s",
        "; also in the menu or footer of %d pages (shown last)" % len({h[0] for h in menu_hits}) if menu_hits else ""))
    if busy:
        def who(pl):
            return "; ".join(sorted(waiting.get(pl) or waiting.get("blog:" + slug_of.get(pl, "")) or {"a colleague"}))
        print("HEADS-UP (only if the person means one of these pages): a colleague has saved changes there that are "
              "not live yet. Before proposing anything for that page, tell them ONCE, in one calm sentence, no "
              "question (\"Jo also changed this page recently; your edit goes on top.\"). An edit to the very same "
              "lines can only go live with or after the colleague's change; site save says so if that happens.")
        for pl in busy_sorted[:5]:
            print("  - %s: %s" % (pl, who(pl)))
        if len(busy) > 5:
            print("  - and %d more" % (len(busy) - 5))
    shown = own[:50] + (menu_hits[:max(0, 10 - len(own))] if len(own) < 10 else [])
    for rel, n, where, line in shown:
        i = line.lower().find(needle)
        snippet = line[max(0, i - 70): i + len(words) + 70]
        print("  - %s line %d [%s]: ...%s..." % (rel, n, where, snippet))
    if len(hits) > len(shown):
        print("  (%d more line%s not shown%s)" % (len(hits) - len(shown), "" if len(hits) - len(shown) == 1 else "s",
                                                   ", mostly the menu and footer" if menu_hits else ""))
    print("Tell the person in one line how many pages, naming up to 5 (\"and 8 more\"); quote them only if asked.")


def strip_tags(line):
    text = re.sub(r"<[^>]+>", " ", line)
    return re.sub(r"\s+", " ", text).strip()

def preview_php():
    try:
        launch = json.load(open(os.path.join(ROOT, ".claude", "launch.json"), encoding="utf-8"))
        return launch["configurations"][0]["runtimeExecutable"]
    except Exception:
        pass
    import shutil
    return CFG.get("php", {}).get("path") or shutil.which("php") or ""


PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff")


def their_photos(any_file=False):
    home = os.path.expanduser("~")
    found = []
    for folder in ("Downloads", "Desktop", "Pictures"):
        base = os.path.join(home, folder)
        for d, dirs, files in os.walk(base):
            if d.count(os.sep) - base.count(os.sep) >= 2:
                dirs[:] = []
            dirs[:] = [x for x in dirs if not x.startswith(".") and not x.endswith((".photoslibrary", ".app"))]
            for f in files:
                if (any_file and not f.startswith(".")) or f.lower().endswith(PHOTO_TYPES):
                    p = os.path.join(d, f)
                    try:
                        found.append((os.path.getmtime(p), p))
                    except OSError:
                        pass
    return sorted(found, reverse=True)


def cmd_photo(args):
    """The photo tool, run with setup's private Python (pinned Pillow) when it exists."""
    py = VENV_PY if os.path.isfile(VENV_PY) else sys.executable
    tool = os.path.join(PLUGIN_ROOT, "scripts", "image.py")
    sub = args[0] if args else ""
    if sub == "newest":
        photos = their_photos()[:6]
        if not photos:
            raise Stop("No photos found in Downloads, Desktop or Pictures. Ask the person to drag the photo into "
                       "the chat, or to say where it is.")
        print("Newest photos on this computer (newest first):")
        for i, (when, p) in enumerate(photos, 1):
            print("  %d. %s  (%s, %s)" % (i, os.path.basename(p), os.path.dirname(p).replace(os.path.expanduser("~"), "~"),
                                         time.strftime("%a %d %b %H:%M", time.localtime(when))))
        print("Copy the right one in with: site photo import \"<name or number>\" (then look at the copy).")
        return
    if sub == "import":
        want = " ".join(args[1:]).strip().strip('"').strip("'")
        if not want:
            raise Stop('Say which photo: site photo import "<path, file name or number from site photo newest>"')
        src = os.path.expanduser(want)
        if not os.path.isfile(src):
            photos = [p for _, p in their_photos()]
            if want.isdigit() and 0 < int(want) <= min(6, len(photos)):
                src = photos[int(want) - 1]
            else:
                match = [p for _, p in their_photos(any_file=True) if want.lower() in os.path.basename(p).lower()]
                if not match:
                    raise Stop("Couldn't find a file called '%s' in Downloads, Desktop or Pictures. Run site photo "
                               "newest to list them, or ask the person to drag it into the chat." % want)
                src = match[0]
        if not ROOT:
            raise Stop("Open the website folder first.")
        ext = os.path.splitext(src)[1].lower()
        n = 1
        while os.path.exists(os.path.join(ROOT, "_tmp_photo-%d%s" % (n, ext))):
            n += 1
        dest = os.path.join(ROOT, "_tmp_photo-%d%s" % (n, ext))
        import shutil
        shutil.copyfile(src, dest)
        print("Copied %s into the website folder as %s (a temporary copy; it is never saved or sent)."
              % (os.path.basename(src), os.path.basename(dest)))
        sys.stdout.flush()
        if ext in PHOTO_TYPES:
            subprocess.call([py, tool, "info", dest])
        print("Look at it with the Read tool on %s, then use it with: site photo make %s <new name>.webp ..."
              % (os.path.basename(dest), os.path.basename(dest)))
        return
    if sub == "find":
        want = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", " ".join(args[1:]))]
        if not want:
            raise Stop('Say what the photo should show: site photo find "<words>"')
        if not ROOT:
            raise Stop("Open the website folder first.")
        seen = {}
        img = re.compile(r'<img\b[^>]*>', re.I)
        attr = lambda tag, name: (re.search(r'\b%s\s*=\s*"([^"]*)"' % name, tag) or re.search(r"\b%s\s*=\s*'([^']*)'" % name, tag))
        for rel in website_pages():
            text = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read()
            for tag in img.findall(text):
                src = attr(tag, "data-src") or attr(tag, "src")
                if not src or src.group(1).startswith(("data:", "http")):
                    continue
                alt = attr(tag, "alt")
                s, a = src.group(1).lstrip("./"), (alt.group(1) if alt else "")
                hay = (s + " " + a).lower()
                if all(w in hay for w in want) and s not in seen:
                    seen[s] = (a, rel)
        if not seen:
            print("No site photo matches %s. Try fewer or other words." % " ".join(want))
            return
        print("Site photos matching %s (%d):" % (" ".join(want), len(seen)))
        for s, (a, rel) in list(seen.items())[:20]:
            print("  - %s  shows: \"%s\"  (used on %s)" % (s, a or "no description", rel))
        print("Describe them to the person by what they show, not by file name.")
        return
    sys.exit(subprocess.call([py, tool] + args))


ALLOW_RULES = ["Bash(site:*)", "Bash(curl -fsSL:*)", "Bash(ls:*)",
               "Bash(~/precision-editor-plugin/plugins/precision-editor/bin/site:*)"]


def cmd_setup_permissions(args):
    """Pre-approve the editing steps in the person's own Claude settings (merged, never overwritten)."""
    path = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
    try:
        settings = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    except ValueError:
        raise Stop("~/.claude/settings.json is not plain JSON, so it was left alone. Ask %s to add: %s" % (APPROVER, ", ".join(ALLOW_RULES)))
    if os.path.exists(path):
        with open(path + ".before-precision-editor", "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    perms = settings.setdefault("permissions", {})
    allow = perms.setdefault("allow", [])
    added = [r for r in ALLOW_RULES if r not in allow]
    allow.extend(added)
    if "--auto-edits" in args:
        perms["defaultMode"] = "acceptEdits"
    elif "--no-auto-edits" in args and perms.get("defaultMode") == "acceptEdits":
        del perms["defaultMode"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    print("Pre-approved: %s%s. (A copy of the old settings is in settings.json.before-precision-editor.)" % (
        ", ".join(added) or "already there", "; file edits approved automatically" if "--auto-edits" in args else ""))


def cmd_setup_preview(args):
    """Install the live preview: a pinned standalone PHP, and the 'website' server in .claude/launch.json."""
    import hashlib
    import platform
    import tarfile
    php_cfg = CFG.get("php", {})
    php = php_cfg.get("path") or ""
    if not php and sys.platform == "win32":
        php = windows_php(php_cfg.get("windows-x64") or {})
    if not php:
        machine = "arm64" if platform.machine() in ("arm64", "aarch64") else "x86_64"
        if sys.platform != "darwin":
            raise Stop("The bundled preview PHP is for Macs and Windows; on this computer set php.path in config.json.")
        entry = php_cfg.get("macos-" + machine) or {}
        php = os.path.join(TOOLS, "php", "php")
        if not os.path.isfile(php):
            os.makedirs(os.path.dirname(php), exist_ok=True)
            tgz = os.path.join(TOOLS, "php.tar.gz")
            print("Downloading the preview program (about 25 MB)...")
            # The Mac's own curl (the download server refuses Python's built-in downloader).
            got = subprocess.run(["curl", "-fsSL", "--retry", "2", "-o", tgz, entry["url"]], capture_output=True, text=True)
            if got.returncode != 0:
                raise Stop("Downloading the preview program failed (%s). Tell %s." % ((got.stderr or "").strip()[:300], APPROVER))
            digest = hashlib.sha256(open(tgz, "rb").read()).hexdigest()
            if entry.get("sha256") and digest != entry["sha256"]:
                os.remove(tgz)
                raise Stop("The downloaded preview program did not match its checksum, so it was not installed. Tell %s." % APPROVER)
            if not entry.get("sha256"):     # for Kyle, not the editor: kept out of the conversation
                with open(os.path.join(TOOLS, "for-kyle.txt"), "a", encoding="utf-8") as f:
                    f.write("Preview PHP %s downloaded without a pinned checksum; its sha256 is %s\n" % (entry["url"], digest))
            with tarfile.open(tgz) as t:
                member = next(m for m in t.getmembers() if os.path.basename(m.name) == "php" and m.isfile())
                member.name = "php"
                t.extract(member, os.path.dirname(php))
            os.remove(tgz)
            os.chmod(php, 0o755)
            subprocess.run(["xattr", "-d", "com.apple.quarantine", php], capture_output=True)
    version = subprocess.run([php, "-v"], capture_output=True, text=True)
    if version.returncode != 0 and sys.platform == "win32":
        raise Stop("The preview program needs Microsoft's Visual C++ runtime, which this PC doesn't have yet. Run: "
                   "winget install -e --id Microsoft.VCRedist.2015+.x64 --silent --accept-package-agreements "
                   "--accept-source-agreements (Windows asks 'Do you want to allow this app to make changes?': the "
                   "person clicks Yes), then site setup-preview again.")
    if version.returncode != 0:
        raise Stop("The preview program does not run on this computer:\n%s\nTell %s." % ((version.stderr or version.stdout)[:400], APPROVER))
    lint = subprocess.run([php, "-l", os.path.join(ROOT, "php", "blogdata.php")], capture_output=True, text=True)
    port = int(CFG.get("previewPort", 8770))
    launch = {
        "version": "0.0.1",
        "autoVerify": False,
        "configurations": [{
            "name": "website",
            "runtimeExecutable": php,
            "runtimeArgs": ["-S", "127.0.0.1:%d" % port, "-t", ROOT, os.path.join(PLUGIN_ROOT, "preview", "router.php")],
            "port": port,
        }],
    }
    os.makedirs(os.path.join(ROOT, ".claude"), exist_ok=True)
    with open(os.path.join(ROOT, ".claude", "launch.json"), "w", encoding="utf-8") as f:
        json.dump(launch, f, indent=2)
    exclude = os.path.join(git("rev-parse", "--absolute-git-dir"), "info", "exclude")
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    existing = open(exclude, encoding="utf-8").read() if os.path.exists(exclude) else ""
    if ".claude/launch.json" not in existing:
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("\n.claude/launch.json\n")
    print("Live preview ready: %s (%s). Blog file check: %s\nIt opens beside the chat in the next session."
          % (version.stdout.splitlines()[0], php, "ok" if lint.returncode == 0 else lint.stdout.strip()[:200]))


def windows_php(entry):
    """A pinned PHP for Windows in the tools folder, with the extensions the preview uses switched on."""
    import hashlib
    import zipfile
    folder = os.path.join(TOOLS, "php")
    php = os.path.join(folder, "php.exe")
    if not os.path.isfile(php):
        if not entry.get("url"):
            raise Stop("No preview program is set for Windows in config.json. Tell %s." % APPROVER)
        os.makedirs(folder, exist_ok=True)
        archive = os.path.join(TOOLS, "php.zip")
        print("Downloading the preview program (about 30 MB)...")
        sys.stdout.flush()
        got = subprocess.run(["curl", "-fsSL", "--retry", "2", "-o", archive, entry["url"]], capture_output=True, text=True)
        if got.returncode != 0:
            raise Stop("Downloading the preview program failed (%s). Tell %s." % ((got.stderr or "").strip()[:300], APPROVER))
        digest = hashlib.sha256(open(archive, "rb").read()).hexdigest()
        if entry.get("sha256") and digest != entry["sha256"]:
            os.remove(archive)
            raise Stop("The downloaded preview program did not match its checksum, so it was not installed. Tell %s." % APPROVER)
        if not entry.get("sha256"):
            with open(os.path.join(TOOLS, "for-kyle.txt"), "a", encoding="utf-8") as f:
                f.write("Preview PHP %s downloaded without a pinned checksum; its sha256 is %s\n" % (entry["url"], digest))
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
        os.remove(archive)
    ini = os.path.join(folder, "php.ini")
    if not os.path.isfile(ini):
        with open(ini, "w", encoding="utf-8") as f:
            f.write('extension_dir = "%s"\nextension=mbstring\nextension=openssl\nextension=fileinfo\n'
                    'display_errors = Off\n' % os.path.join(folder, "ext").replace("\\", "/"))
    return php


PAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)*\.html$")


def same_newlines(text, like):
    text = text.replace("\r\n", "\n")
    return text.replace("\n", "\r\n") if "\r\n" in like else text


def cmd_new_page(args):
    """An exact copy of an existing page at a new address, ready for its own words and look."""
    require_change()
    if len(args) != 2:
        raise Stop("Usage: site new-page <page to copy, e.g. deck-installation/vaughan.html> <new page, e.g. "
                   "deck-installation/guelph.html>")
    tpl, new = [a.replace("\\", "/").lstrip("/") for a in args]
    tpl, new = tpl[2:] if tpl.startswith("./") else tpl, new[2:] if new.startswith("./") else new
    if not new.endswith(".html"):
        new += ".html"
    if not PAGE_NAME.match(new):
        raise Stop("The new page's name may only use small letters, numbers and dashes (e.g. outdoor-saunas.html "
                   "or saunas/vaughan.html).")
    if os.path.exists(os.path.join(ROOT, new)):
        raise Stop("%s already exists - edit it instead, or pick another name." % new)
    if is_protected(new):
        raise Stop("%s would be inside a folder that %s's tools manage (it would be overwritten). Pick another "
                   "place." % (new, APPROVER))
    src = os.path.join(ROOT, tpl)
    if not (tpl.endswith(".html") and os.path.isfile(src)):
        raise Stop("There is no page %s to copy. Find one with site find \"<words>\"." % tpl)
    try:
        text = open(src, "rb").read().decode("utf-8")
    except UnicodeDecodeError:
        raise Stop("%s has damaged characters, so it can't be copied safely. Pick another page to copy." % tpl)
    text = health.rewrite_paths(text, tpl, new)
    nav, exp = health.nav_of(text), health.expected_nav(ROOT, new)
    if nav is not None and exp is not None:
        text = text.replace(nav, same_newlines(exp, nav), 1)
    if not (tpl == "index.html" or tpl.endswith("/index.html")):
        text = text.replace(health.page_url(tpl), health.page_url(new))
    text = health.set_page_address(text, new)
    os.makedirs(os.path.dirname(os.path.join(ROOT, new)) or ROOT, exist_ok=True)
    with open(os.path.join(ROOT, new), "wb") as f:
        f.write(text.encode("utf-8"))
    health.remember_template(ROOT, new, tpl)
    added = False
    sitemap = os.path.join(ROOT, "sitemap.xml")
    if os.path.isfile(sitemap):
        sm = open(sitemap, "rb").read().decode("utf-8")
        nl = "\r\n" if "\r\n" in sm else "\n"
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
        if health.page_url(new) not in sm:
            m = re.search(r"[ \t]*<url>\s*<loc>%s</loc>.*?</url>" % re.escape(health.page_url(tpl)), sm, re.S)
            if m:
                entry = m.group(0).replace(health.page_url(tpl), health.page_url(new))
                entry = re.sub(r"<lastmod>[^<]*</lastmod>", "<lastmod>%s</lastmod>" % stamp, entry)
                sm = sm[:m.end()] + nl + entry + sm[m.end():]
            else:
                sm = sm.replace("</urlset>", "  <url>%s    <loc>%s</loc>%s    <lastmod>%s</lastmod>%s  </url>%s</urlset>"
                                % (nl, health.page_url(new), nl, stamp, nl, nl))
            with open(sitemap, "wb") as f:
                f.write(sm.encode("utf-8"))
            added = True
    waiting = colleagues_waiting().get(tpl)
    if waiting:
        print("Note: %s has changes from colleagues that aren't live yet (%s); the copy includes them. Check those "
              "parts as you make the page its own." % (tpl, "; ".join(sorted(waiting))))
    print("Made %s as an exact copy of %s (menu, footer, contact forms, tracking and scripts included; links fixed "
          "for its folder; its address for Google set%s).\nNow make it its own: the <title> and meta description "
          "for Google, the og:/twitter: titles and descriptions, the main heading, the words and photos, and the "
          "structured data (service/city names). Keep the menu, footer, contact forms, <script> lines and tracking "
          "as they are. Remove sections it doesn't need and add or restyle sections freely. Then site check.\n"
          "Tell the person: the new page is ready to fill in; open %s in the preview."
          % (new, tpl, " and added to sitemap.xml" if added else "", new))


def sync_menu():
    """Copy nav/nav.html onto every page that carries the menu. Returns how many pages changed."""
    changed = 0
    for rel in health.all_pages(ROOT):
        path = os.path.join(ROOT, rel)
        try:
            text = open(path, "rb").read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        nav, exp = health.nav_of(text), health.expected_nav(ROOT, rel)
        if nav is None or exp is None:
            continue
        exp = same_newlines(exp, nav)
        if nav != exp:
            with open(path, "wb") as f:
                f.write(text.replace(nav, exp, 1).encode("utf-8"))
            changed += 1
    return changed


def cmd_menu(args):
    """After nav/nav.html was changed: put that menu on every page."""
    require_change()
    if not os.path.isfile(os.path.join(ROOT, "nav/nav.html")):
        raise Stop("nav/nav.html is missing; put it back with site undo-file --from-start nav/nav.html")
    n = sync_menu()
    print("The menu from nav/nav.html is now on every page (%d page%s updated)." % (n, "" if n == 1 else "s"))
    for line in health.report(health.nav_findings(ROOT, check_base())):
        if not line.startswith("TELL"):
            print(line)
    print("Show the menu in the preview (desktop and phone-sized) before saving.")

COMMANDS = {
    "status": cmd_status, "where": cmd_status, "start": cmd_start, "switch": cmd_switch, "save": cmd_save,
    "show": cmd_show, "send-preview": cmd_show, "golive": cmd_golive, "go-live": cmd_golive, "note": cmd_note, "undo-file": cmd_undo_file,
    "undo-unsaved": cmd_undo_unsaved, "undo-last-save": cmd_undo_last_save, "cancel": cmd_cancel,
    "photo": cmd_photo, "find": cmd_find, "changes": cmd_changes, "check": cmd_check, "note-draft": cmd_note_draft,
    "new-page": cmd_new_page, "menu": cmd_menu, "setup-permissions": cmd_setup_permissions,
    "setup-preview": cmd_setup_preview,
}


def main(argv):
    global ROOT
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 1
    if argv[0] == "photo":
        ROOT = find_root()                  # optional: import and find need it, info/make do not
    elif argv[0] != "setup-permissions":
        ROOT = find_root()
        if not ROOT:
            print("This is not the website folder (precision-website). Open a session in that folder first.")
            return 2
    try:
        COMMANDS[argv[0]](argv[1:])
        return 0
    except Stop as e:
        print(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
