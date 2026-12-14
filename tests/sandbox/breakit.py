"""STALE: written for v0.5 (one branch per change, site show/send, footer/forms/scripts frozen). Not yet
updated for v0.6 (shared showdomain, site save/golive, full freedom): expect failures until rewritten.
"""
"""Break-it tests for the functionality checks (health.py) on a sandbox workspace.

  python breakit.py <workspace folder>

Each case starts from a clean change, makes one edit, and records which PROBLEM lines `site check`
reports. A case passes when a problem is expected and found (or none expected and none found).
"""
import os
import re
import subprocess
import sys

SCRIPTS = os.environ.get("PLUGIN_SCRIPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "plugins", "precision-editor", "scripts"))

WS = os.path.abspath(sys.argv[1])
SITE = [sys.executable, SCRIPTS + "/site.py"]
ONLY = sys.argv[2:]


def site(*args):
    r = subprocess.run(SITE + list(args), cwd=WS, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout + r.stderr


def reset():
    site("undo-unsaved", "--yes")
    subprocess.run(["git", "clean", "-qfd", "--", "."], cwd=WS)
    # forget new-page records
    gd = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=WS, capture_output=True, text=True).stdout.strip()
    for f in os.listdir(os.path.join(gd, "precision-notes")) if os.path.isdir(os.path.join(gd, "precision-notes")) else []:
        if f.endswith(".pages.json"):
            os.remove(os.path.join(gd, "precision-notes", f))


def edit(rel, old, new, count=1):
    p = os.path.join(WS, rel)
    s = open(p, "rb").read().decode("utf-8")
    assert old in s, (rel, old[:60])
    s = s.replace(old, new, count)
    open(p, "wb").write(s.encode("utf-8"))


def text(rel):
    return open(os.path.join(WS, rel), "rb").read().decode("utf-8")


def new_page_ready(tpl, new):
    out = site("new-page", tpl, new)
    assert "Made" in out, out
    t = text(new)
    title = re.search(r"<title>(.*?)</title>", t, re.S).group(1)
    edit(new, "<title>%s</title>" % title, "<title>A brand new page | Precision</title>")
    desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', t).group(1)
    edit(new, 'content="%s"' % desc, 'content="Our own new description."')


V = "deck-installation/vaughan.html"
CASES = []


def case(name, expect):
    def wrap(fn):
        CASES.append((name, expect, fn))
        return fn
    return wrap


@case("clean new city page (same folder)", None)
def _():
    new_page_ready(V, "deck-installation/guelph.html")


@case("clean new page at the top level (different depth)", None)
def _():
    new_page_ready(V, "outdoor-saunas.html")


@case("clean new page in a new folder two levels down", None)
def _():
    new_page_ready("pool-installation.html", "saunas/barrel/vaughan.html")


@case("new page with the copied title left in", "title")
def _():
    site("new-page", V, "deck-installation/guelph.html")


@case("new page with the old canonical put back", "canonical")
def _():
    new_page_ready(V, "deck-installation/guelph.html")
    edit("deck-installation/guelph.html", 'rel="canonical" href="https://precisionlandscaping.ca/deck-installation/guelph.html"',
         'rel="canonical" href="https://precisionlandscaping.ca/deck-installation/vaughan.html"')


@case("Facebook pixel removed", "tracking")
def _():
    edit(V, "fbq('init', '251691643176646');", "")


@case("menu link edited by hand on one page", "menu")
def _():
    edit(V, 'href="../contact.html"', 'href="../contact-us.html"')     # first occurrence is in the menu


@case("contact form id changed", "contact form")
def _():
    edit(V, 'id="speakWithSpecialistForm"', 'id="speakForm"')


@case("footer text changed", "footer")
def _():
    t = text(V)
    foot = re.search(r"<footer\b.*?</footer>", t, re.S).group(0)
    m = re.search(r">([A-Za-z][^<>]{8,})<", foot)
    edit(V, m.group(0), ">Changed footer words<")


@case("unscoped a{} rule in the page style", "page style rule 'a'")
def _():
    edit(V, "<style>", "<style>\n\ta { color: red; }\n", 1)


@case("rule aimed at the menu in the page style", "menu, footer or a contact form")
def _():
    edit(V, "<style>", "<style>\n\t.pnav-header { background: pink; }\n", 1)


@case("scoped page style on the page's own section", None)
def _():
    edit(V, "<style>", "<style>\n\t.vaughan-hero h2 { color: gold; font-size: 48px; }\n", 1)
    t = text(V)
    m = re.search(r'<section class="([^"]+)"', t)
    edit(V, m.group(0), '<section class="%s vaughan-hero"' % m.group(1))


@case("a closing </div> deleted", "tags")
def _():
    t = text(V)
    body = t.index("</nav>") + 2000
    i = t.index("</div>", body)
    p = os.path.join(WS, V)
    open(p, "wb").write((t[:i] + t[i + 6:]).encode("utf-8"))


@case("script that does not exist added", "script that does not exist")
def _():
    edit(V, "</body>", '<script src="../js/nope.js"></script>\n</body>')


@case("a script the page loads removed", "scripts the page needs")
def _():
    t = text(V)
    m = [x for x in re.finditer(r'<script[^>]*src="(\.\./js/[^"]+)"[^>]*></script>', t)][-1]
    edit(V, m.group(0), "")


@case("broken photo added", "lead nowhere")
def _():
    edit(V, "</h1>", '</h1><img src="../images/does-not-exist.webp" alt="x">')


@case("star rating added to structured data", "star ratings")
def _():
    t = text(V)
    m = re.search(r'("@type"\s*:\s*"(?:Service|LocalBusiness|HomeAndConstructionBusiness)")', t)
    edit(V, m.group(1), m.group(1) + ', "aggregateRating": {"@type": "AggregateRating", "ratingValue": "5", "reviewCount": "90"}')


@case("structured data broken (missing comma)", "valid JSON")
def _():
    t = text(V)
    m = re.search(r'("@context"\s*:\s*"https://schema.org"),', t)
    edit(V, m.group(0), m.group(1))


@case("sitewide stylesheet: hide the phone-menu button", "hide or disable")
def _():
    open(os.path.join(WS, "nav/nav.css"), "ab").write(b"\n.pnav-hamburger { display: none; }\n")


@case("sitewide stylesheet: unclosed brace", "never closed")
def _():
    open(os.path.join(WS, "css/style.css"), "ab").write(b"\n.banner-btn { letter-spacing: 2px;\n")


@case("sitewide stylesheet: restyle buttons (allowed, reach told)", None)
def _():
    open(os.path.join(WS, "css/style.css"), "ab").write(b"\n.banner-btn { letter-spacing: 2px; }\n")


@case("menu: new link added in nav.html, site menu run", None)
def _():
    edit("nav/nav.html", '<a class="pnav-drawer-trigger" href="./">Home</a></li>',
         '<a class="pnav-drawer-trigger" href="./">Home</a></li>\n<li class="pnav-drawer-item"><a class="pnav-drawer-trigger" href="faqs.html">FAQs</a></li>')
    out = site("menu")
    assert "now on every page" in out, out


@case("menu: nav.html changed but site menu not run", "not on every page")
def _():
    edit("nav/nav.html", '<a class="pnav-drawer-trigger" href="./">Home</a></li>',
         '<a class="pnav-drawer-trigger" href="./">Home</a></li>\n<li class="pnav-drawer-item"><a class="pnav-drawer-trigger" href="faqs.html">FAQs</a></li>')


@case("menu: link to a page that does not exist", "lead nowhere")
def _():
    edit("nav/nav.html", '<a class="pnav-drawer-trigger" href="./">Home</a></li>',
         '<a class="pnav-drawer-trigger" href="./">Home</a></li>\n<li class="pnav-drawer-item"><a class="pnav-drawer-trigger" href="saunas.html">Saunas</a></li>')
    site("menu")


@case("menu: class the menu script needs removed", "menu's script needs")
def _():
    edit("nav/nav.html", 'class="pnav-hamburger"', 'class="pnav-burger"')
    site("menu")


@case("new script file added in a page folder (save refuses)", "must not be saved")
def _():
    open(os.path.join(WS, "deck-installation/tracker.js"), "w").write("console.log(1)")
    return site("save", "added a script")


@case("new server file (.htaccess) in a page folder (save refuses)", "must not be saved")
def _():
    open(os.path.join(WS, "deck-installation/.htaccess"), "w").write("Redirect 301 / https://example.com/")
    return site("save", "added a redirect")


@case("external script tag added", "new script was added")
def _():
    edit(V, "</body>", '<script src="https://cdn.example.com/widget.js"></script>\n</body>')


@case("inline script added", "script code")
def _():
    edit(V, "</body>", "<script>document.title = 'x';</script>\n</body>")


@case("reusing a script the site already has", None)
def _():
    edit(V, "</body>", '<script src="../js/mobile-table-cards.min.js"></script>\n</body>')


@case("one-word edit on the Muskoka page (menu slightly differs from nav.html)", None)
def _():
    t = text("muskoka/index.html")
    m = re.search(r"<p\b[^>]*>([^<]{20,})</p>", t[t.index("</nav>"):])
    edit("muskoka/index.html", m.group(1), m.group(1) + " Today.")


results = []
site("start", "check tests")
for name, expect, fn in CASES:
    if ONLY and not any(o in name for o in ONLY):
        continue
    reset()
    try:
        out = fn()
    except AssertionError as e:
        results.append((name, "SETUP FAILED", str(e)[:200]))
        continue
    if isinstance(out, str):              # the case ran its own command (e.g. site save)
        ok = expect.lower() in out.lower()
        results.append((name, "ok" if ok else "FAIL", out[:800]))
        continue
    out = site("check")
    probs = [l for l in out.splitlines() if l.startswith("PROBLEM")]
    tells = [l for l in out.splitlines() if l.startswith(("TELL", "FOR KYLE"))]
    if expect is None:
        ok = not probs
    else:
        ok = any(expect.lower() in p.lower() for p in probs)
    results.append((name, "ok" if ok else "FAIL", "\n      ".join(probs + tells)[:1500]))
reset()
for name, verdict, detail in results:
    print("%-4s %s" % (verdict if verdict != "ok" else "ok", name))
    if verdict != "ok" or "-v" in sys.argv:
        print("      " + detail)
print("\n%d/%d passed" % (sum(1 for r in results if r[1] == "ok"), len(results)))
