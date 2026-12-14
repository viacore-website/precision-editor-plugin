"""Shared helpers for the precision-editor hook scripts (standard library only)."""
import json
import os
import re
import subprocess
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def config():
    with open(os.path.join(PLUGIN_ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    extra = os.environ.get("PRECISION_EDITOR_TEST_CONFIG")      # sandbox tests only: overrides some values
    if extra and os.path.isfile(extra):
        with open(extra, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


def hook_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def git(cwd, *args, timeout=10):
    """stdout of a git command, or None if it failed or git is missing."""
    try:
        r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except Exception:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def site_root(path):
    """Top folder of the Precision site checkout that contains `path`, or None."""
    d = path if os.path.isdir(path) else os.path.dirname(path)
    while d and not os.path.isdir(d):          # a file in a folder that does not exist yet
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    if not d:
        return None
    top = git(d, "rev-parse", "--show-toplevel")
    if not top:
        return None
    origin = git(top, "remote", "get-url", "origin") or ""
    repo = config()["repo"].lower()
    return os.path.normpath(top) if repo in origin.lower().replace(".git", "") else None


def branch(root):
    return git(root, "branch", "--show-current") or ""


def deny(reason):
    """PreToolUse: refuse the tool call and tell Claude why."""
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


# ---- what editors may change ----------------------------------------------------------------
# Editors have full freedom over the WEBSITE: pages, stylesheets, scripts, forms, the footer, the
# menu, PHP templates, .htaccess. The checks in health.py make sure an edit does not break how the
# site works. What stays Kyle's is the repo's MACHINERY (deploy workflows that hold the FTP logins,
# build and deploy scripts) and GENERATED pages (Kyle's build scripts overwrite hand edits).
MACHINERY_PREFIXES = (".github/", "dev-files/", "node_modules/", "outdated/", "_audit/")
MACHINERY_FILES = {"gitkey", "gitkey.pub", ".gitignore", ".gitattributes", "package.json", "package-lock.json",
                   "minify_css.js"}
GENERATED_PREFIXES = ("portfolio/",)            # dev-files/build_portfolio_page.py
GENERATED_FILES = {"design-portfolio.html"}     # dev-files/build_design_portfolio.py

# Readable source -> minified copy the pages load (fallback when dev-files/minify.js can't be read).
EDITABLE_STYLES = ("css/", "nav/nav.css", "new-website/assets/css/")
_PAIRS = {}


def min_pairs(root):
    """{source: minified copy} from dev-files/minify.js (the same list `npm run minify` uses)."""
    if root in _PAIRS:
        return _PAIRS[root]
    pairs = {}
    try:
        with open(os.path.join(root, "dev-files", "minify.js"), encoding="utf-8") as f:
            for src, out in re.findall(r"\[\s*'([^']+)'\s*,\s*'([^']+)'\s*\]", f.read()):
                pairs[src] = out
    except OSError:
        pass
    _PAIRS[root] = pairs
    return pairs


def is_style_source(rel):
    rel = rel.replace("\\", "/")
    return rel.endswith(".css") and ".min." not in rel and rel.startswith(EDITABLE_STYLES)


def min_of(rel, root=None):
    """css/style.css -> css/style.min.css (the copy the pages load)."""
    if root and rel in min_pairs(root):
        return min_pairs(root)[rel]
    base, ext = os.path.splitext(rel)
    return base + ".min" + ext


def has_min_copy(root, rel):
    """A readable source whose minified copy the pages load (CSS or JS)."""
    rel = rel.replace("\\", "/")
    if ".min." in rel or not rel.endswith((".css", ".js")):
        return False
    if root and min_pairs(root):
        return rel in min_pairs(root)
    return is_style_source(rel)


def source_of_min(root, rel):
    rel = rel.replace("\\", "/")
    for src, out in min_pairs(root).items():
        if out == rel:
            return src
    if rel.endswith(".min.css") and is_style_source(rel[:-8] + ".css"):
        return rel[:-8] + ".css"
    return None


def is_machinery(rel):
    rel = rel.replace("\\", "/")
    if rel.startswith("./"):
        rel = rel[2:]
    return rel in MACHINERY_FILES or rel.startswith(MACHINERY_PREFIXES)


def is_generated(rel):
    rel = rel.replace("\\", "/")
    if rel.startswith("./"):
        rel = rel[2:]
    return rel in GENERATED_FILES or rel.startswith(GENERATED_PREFIXES)


def is_protected(rel):
    """A file editors may not change: the repo's machinery and generated pages."""
    rel = rel.replace("\\", "/")
    if rel.startswith("./"):
        rel = rel[2:]
    if rel.startswith(".claude/"):
        return False                      # Claude Code's own settings: never part of a change
    return is_machinery(rel) or is_generated(rel)


def why_protected(rel, approver):
    if is_generated(rel):
        return ("'%s' is made by %s's build script, which would overwrite any edit made here. Pass the wish on "
                "to %s with site note instead (in plain words: that page is produced automatically)." % (rel, approver, approver))
    return ("'%s' is part of the machinery that publishes the website (not the website itself), so only %s "
            "changes it. Explain that in plain words; if it's really needed, pass it on with site note." % (rel, approver))


CODE_TYPES = (".js", ".mjs", ".cjs", ".php", ".phtml", ".phar", ".py", ".sh", ".cgi", ".pl")


# ---- the open change: a label on the shared copy (every save carries it) ---------------------
def notes_dir(root):
    gitdir = git(root, "rev-parse", "--absolute-git-dir") or os.path.join(root, ".git")
    return os.path.join(gitdir, "precision-notes")


def open_change(root):
    """{'id', 'title'} of the change the person is working on, or {}."""
    try:
        with open(os.path.join(notes_dir(root), "current.json"), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) and data.get("id") else {}
    except (OSError, ValueError):
        return {}
