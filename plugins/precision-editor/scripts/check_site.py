"""PostToolUse (Bash): after any shell command in the website folder, look at what changed.

Shell commands (sed, python scripts, rm, redirects...) do not pass through the Edit/Write guard,
so this checks the result instead: a machinery file changed or deleted, the menu edited inside a
page, or special characters damaged, is reported back to Claude straight away with how to put it right.
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import hook_input, site_root, is_protected, why_protected  # noqa: E402
from encoding import problems, shared_block_changes  # noqa: E402

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

data = hook_input()
root = site_root(data.get("cwd") or os.getcwd())
if not root:
    sys.exit(0)
r = subprocess.run(["git", "-C", root, "status", "--porcelain", "--untracked-files=all"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
shared, damaged, blocks = [], [], []
recent = time.time() - 600
for line in r.stdout.splitlines():
    rel = line[3:].strip().strip('"')
    if " -> " in rel:
        rel = rel.split(" -> ", 1)[1]
    if rel.startswith(".claude/"):
        continue
    if is_protected(rel):
        shared.append(rel)
        continue
    full = os.path.join(root, rel)
    if line[:2].strip() in ("M", "MM", "AM", "A", "??") and os.path.isfile(full) and os.path.getmtime(full) > recent:
        for p in problems(root, rel, full):
            damaged.append("%s: %s" % (rel, p))
        for b in shared_block_changes(root, rel, full):
            blocks.append("%s in %s" % (b, rel))

msgs = []
if shared:
    msgs.append("Files outside the website itself were changed or deleted: %s. %s Put them back now with: site "
                "undo-file %s" % (", ".join(shared), why_protected(shared[0], "Kyle"), " ".join(shared)))
if blocks:
    msgs.append("The menu was edited inside a page: %s. The menu must be the same on every page: undo that part, make "
                "the change in nav/nav.html, then run site menu."
                % "; ".join(blocks[:8]) + (" (and %d more)" % (len(blocks) - 8) if len(blocks) > 8 else ""))
if damaged:
    msgs.append("Special characters look damaged in: %s. Put the original characters back (or site undo-file "
                "<file>)." % "; ".join(damaged))
if msgs:
    print("\n".join(msgs), file=sys.stderr)
    sys.exit(2)
sys.exit(0)
