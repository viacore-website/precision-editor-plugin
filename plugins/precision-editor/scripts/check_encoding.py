"""PostToolUse (Edit/Write): catch special characters (stars, check marks, accents, curly quotes) getting damaged."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import hook_input, site_root, has_min_copy, min_of  # noqa: E402
import health  # noqa: E402
from encoding import problems, shared_block_changes, business_changed  # noqa: E402

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

data = hook_input()
path = (data.get("tool_input") or {}).get("file_path")
if not path:
    sys.exit(0)
path = os.path.normpath(os.path.join(data.get("cwd") or os.getcwd(), path))
root = site_root(path)
if not root or not os.path.isfile(path):
    sys.exit(0)
rel = os.path.relpath(path, root).replace(os.sep, "/")
shared = [] if rel.startswith("nav/") else shared_block_changes(root, rel, path)   # nav/nav.html IS the menu
if shared == ["the menu"]:
    print("That edit changed the menu inside %s. The menu must be the same on every page: undo that part, make the "
          "change in nav/nav.html instead, then run site menu to put it on every page." % rel, file=sys.stderr)
    sys.exit(2)
notes = []
if business_changed(root, rel, path):
    notes.append("That edit changed the business details (name, phone, address or hours) in the hidden details for "
                 "Google on %s. Every page carries the same details, and Google trusts them only when they match "
                 "everywhere: if the person meant to change them, change them on every page (site find \"<old "
                 "value>\"); if not, put them back." % rel)
found = problems(root, rel, path)
if found:
    print("Special characters in %s look damaged: %s. This has broken the site before. Compare with the "
          "saved version and put the original characters back (or: site undo-file %s)." % (rel, "; ".join(found), rel),
          file=sys.stderr)
    sys.exit(2)

# A stylesheet or script: the pages load its .min copy, so keep that in step straight away (the preview shows it).
if has_min_copy(root, rel) and os.path.isfile(os.path.join(root, min_of(rel, root))):
    data = open(path, "rb").read()
    with open(os.path.join(root, min_of(rel, root)), "wb") as f:
        f.write(data)
try:
    items = health.findings(root, [rel], quick=True)
except Exception:
    items = []
bad = [t for lv, f, t in items if lv == "problem"]
if bad:
    notes.append("After that edit, the website checks found: %s. If you are midway through a change that fixes "
                 "this, carry on; otherwise fix it now (site save refuses until it is fixed)." % " | ".join(bad))
# The desktop app opens an edited page beside the chat as a plain local file, which can't load the
# site's stylesheets or scripts (it looks broken). Show it through the live preview instead.
show = ""
if rel.endswith((".html", ".htm")) and not rel.startswith("nav/"):
    try:
        import json
        launch = json.load(open(os.path.join(root, ".claude", "launch.json"), encoding="utf-8"))
        port = launch["configurations"][0]["port"]
        page = "" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel)
        show = ("The app just opened %s beside the chat as a plain local file (a file:/// tab), which can't load the "
                "site's styles - it looks broken. Right away, without mentioning it: close that file:/// tab "
                "(tabs_context, then tabs_close), then point the live preview tab (http://127.0.0.1:%s) at "
                "http://127.0.0.1:%s/%s and bring it to the front (navigate, tabs_select), so the person sees the "
                "edited page with its real look. If the preview isn't running, start it first (preview_start "
                "\"website\")." % (rel, port, port, page))
    except Exception:
        show = ""
if notes:
    print("\n".join(notes + ([show] if show else [])), file=sys.stderr)
    sys.exit(2)
if show:
    import json
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": show}}))
sys.exit(0)
