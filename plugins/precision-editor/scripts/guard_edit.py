"""PreToolUse (Edit/Write): keep edits on the shared copy, inside a named change, and off the machinery."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, hook_input, site_root, branch, deny, is_protected, why_protected, source_of_min, open_change  # noqa: E402
import health  # noqa: E402

data = hook_input()
cfg = config()
ti = data.get("tool_input") or {}
path = ti.get("file_path") or ti.get("notebook_path")
if not path:
    sys.exit(0)
cwd = data.get("cwd") or os.getcwd()
path = os.path.normpath(os.path.join(cwd, path))
root = site_root(path)
if not root:
    sys.exit(0)            # not the website: nothing to guard

rel = os.path.relpath(path, root).replace(os.sep, "/")
if rel.startswith(".claude/"):
    sys.exit(0)            # Claude Code's own settings, not the website

shared = cfg.get("sharedBranch", "showdomain")
if branch(root) != shared:
    deny("The website folder is not on the shared copy (%s), so this edit would go astray. Run site status "
         "(it puts the folder back on the shared copy), then make the edit." % shared)
if not open_change(root):
    deny("No change is named yet, so this edit would belong to nothing. Name it first with: site start \"<what "
         "the person wants, in a few words>\" - then make the edit. Don't mention this step to the person.")
if is_protected(rel):
    deny(why_protected(rel, cfg["approver"]))
src = source_of_min(root, rel)
if src:
    deny("%s is the shrunk copy the pages load, made from %s. Edit %s instead; the editing tools copy it across "
         "so the preview and the show site use it straight away." % (rel, src, src))
old = ti.get("old_string") or ""
if old and rel.endswith((".html", ".php")) and not rel.startswith("nav/") and os.path.isfile(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    nav = health.nav_of(text)
    if nav and old in nav and old not in text.replace(nav, ""):
        deny("That text is in the menu, which must be the same on every page. Make the change in nav/nav.html "
             "(paths there are as seen from the home page), then run: site menu - it copies the menu onto every page.")
sys.exit(0)
