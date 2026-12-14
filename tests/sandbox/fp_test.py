"""False-positive test: copy every existing page to a new page in another folder (site new-page),
give each its own title + description, then run the checks. Expect no PROBLEM lines.

  python fp_test.py <workspace folder>
"""
import os
import re
import sys

SCRIPTS = os.environ.get("PLUGIN_SCRIPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "plugins", "precision-editor", "scripts"))
import time

WS = os.path.abspath(sys.argv[1])
sys.path.insert(0, SCRIPTS)
os.chdir(WS)
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("editor_site", SCRIPTS + "/site.py")
editor_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(editor_site)
import health  # noqa: E402
from common import is_protected  # noqa: E402

assert hasattr(editor_site, "cmd_new_page"), "wrong site module"
editor_site.ROOT = WS
pages = [p for p in health.all_pages(WS) if p.endswith(".html") and not is_protected(p)
         and "<title" in (health.read(WS, p) or "")]      # fragments (footer/footer.html) are not pages
made = []
t = time.time()
for p in pages:
    name = re.sub(r"[^a-z0-9-]", "-", p[:-5].replace("/", "-").lower()).strip("-")
    new = ("fp-%s.html" % name) if "/" in p else ("fp/%s.html" % name)
    try:
        editor_site.cmd_new_page([p, new])
    except editor_site.Stop as e:
        print("SKIP", p, str(e)[:120])
        continue
    except Exception as e:  # noqa: BLE001
        print("ERROR", p, repr(e)[:200])
        continue
    s = open(new, "rb").read().decode("utf-8")
    s = re.sub(r"<title>.*?</title>", "<title>FP %s</title>" % name, s, count=1, flags=re.S)
    s = re.sub(r'(<meta\s+name=["\']description["\']\s+content=["\'])[^"\']*', r"\g<1>FP description %s" % name, s, count=1)
    open(new, "wb").write(s.encode("utf-8"))
    made.append(new)
print("made %d pages in %.0fs" % (len(made), time.time() - t), flush=True)
bad = {}
for new in made:
    for lv, f, text in health.findings(WS, [new]):
        if lv == "problem":
            bad.setdefault(text[:110], []).append(new)
    # new-page completeness checks run only in full mode
    for lv, f, text in health.page_findings(WS, health.fork_point(WS), new):
        if lv == "problem":
            bad.setdefault(text[:110], []).append(new)
for text, where in sorted(bad.items(), key=lambda kv: -len(kv[1])):
    print("%4d  %s   e.g. %s" % (len(set(where)), text, sorted(set(where))[:3]))
print("pages with a problem: %d of %d (%.0fs)" % (len({w for v in bad.values() for w in v}), len(made), time.time() - t))

# Phase 2: a one-word text edit on every existing page must pass too.
bad2, edited = {}, 0
for p in pages:
    s = open(p, "rb").read().decode("utf-8", "replace")
    start = s.find("</nav>")
    m = re.search(r"<p\b[^>]*>([^<]{20,})</p>", s[start if start > 0 else 0:])
    if not m:
        continue
    raw = open(p, "rb").read()
    new = s.replace(m.group(1), m.group(1) + " Today.", 1)
    open(p, "wb").write(new.encode("utf-8"))
    edited += 1
    for lv, f, text in health.findings(WS, [p]):
        if lv == "problem":
            bad2.setdefault(text[:110], []).append(p)
    open(p, "wb").write(raw)
for text, where in sorted(bad2.items(), key=lambda kv: -len(kv[1])):
    print("%4d  %s   e.g. %s" % (len(set(where)), text, sorted(set(where))[:3]))
print("existing pages with a one-word edit flagged: %d of %d" % (len({w for v in bad2.values() for w in v}), edited))
