"""Does the site still WORK after this change? (standard library only)

Editors have full freedom over the website: pages, designs, stylesheets, scripts, contact forms, the
footer, the menu, PHP templates and server rules. These checks compare every changed file with how
it was before (a new page: with the page it was copied from) and look only for what breaks how the
site works - never at taste:

  - tracking tags (Google Ads/Analytics, Tag Manager, Facebook, TikTok) all still there
  - the menu identical to nav/nav.html on every page; menu links lead somewhere
  - contact forms still send: the form, its fields, the honeypot and the messages the sending script
    (js/form-submit.js) looks for are all still there, and that script still sends to the same place
  - scripts the page still needs are still loaded; new ones point at real files
  - every new link, photo and file the page points at exists
  - tags still close properly (a missing </div> breaks the layout further down)
  - structured data still valid JSON, no star ratings added
  - a new page has its own address, title and description (not the copied page's)
  - stylesheets and scripts are valid (no unclosed braces, scripts parse), never hide the menu or forms
  - PHP files still parse; server rules (.htaccess) keep their blocks closed and their lines complete

Each finding has a level:
  problem  must be fixed before the change goes to the review site or to Kyle
  tell     tell the person (and Kyle, in the note)
  kyle     goes into the note for Kyle; nothing for the person to do
"""
import json
import os
import posixpath
import re
import subprocess
import sys
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, is_style_source, min_of, has_min_copy, source_of_min  # noqa: E402

CFG = config()
LIVE = CFG.get("liveSite", "https://precisionlandscaping.ca").rstrip("/")
VIRTUAL_DEPTH = {"blog-article.php": "../", "pools/blog-article.php": "../../"}
SKIP_DIRS = {"nav", "new-website", ".git", ".claude", "dev-files", "node_modules", "outdated", "_audit", "snippets"}
RECORD_DIR = "precision-notes"
SHARED = CFG.get("sharedBranch", "showdomain")
APPROVER = CFG.get("approver", "Kyle")


# ---- git --------------------------------------------------------------------------------------
def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True)
    return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else None


CRLF = "\r\n"


def at(root, ref, rel):
    """A file's text at a commit, or None if it did not exist there."""
    if not ref:
        return None
    r = subprocess.run(["git", "-C", root, "show", "%s:%s" % (ref, rel)], capture_output=True)
    return r.stdout.decode("utf-8", "replace").replace(CRLF, "\n") if r.returncode == 0 else None


def fork_point(root):
    """What the checks compare with: the shared copy as this computer and GitHub last had it in common."""
    return git(root, "merge-base", "HEAD", "origin/" + SHARED) or git(root, "rev-parse", "HEAD")


def read(root, rel):
    try:
        with open(os.path.join(root, rel), "rb") as f:
            return f.read().decode("utf-8", "replace").replace(CRLF, "\n")   # compare text, not line endings
    except OSError:
        return None


def changed_files(root, base):
    """Files this change touches (saved or not), and which of them are new."""
    out = set()
    if base:
        out |= set(filter(None, (git(root, "diff", "--name-only", "--no-renames", base) or "").split("\n")))
    out |= set(filter(None, (git(root, "ls-files", "--others", "--exclude-standard") or "").split("\n")))
    return sorted(f for f in out if not f.startswith(".claude/"))


# ---- new pages remember which page they were copied from -------------------------------------
def record_path(root):
    gitdir = git(root, "rev-parse", "--absolute-git-dir") or os.path.join(root, ".git")
    return os.path.join(gitdir, RECORD_DIR, "new-pages.json")


def templates(root):
    try:
        with open(record_path(root), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def remember_template(root, rel, template):
    data = templates(root)
    data[rel] = template
    os.makedirs(os.path.dirname(record_path(root)), exist_ok=True)
    with open(record_path(root), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def baseline(root, base, rel):
    """(text before the change, where it came from). A new page is compared with its template."""
    old = at(root, base, rel)
    if old is not None:
        return old, rel
    tpl = templates(root).get(rel)
    if not tpl:
        folder = posixpath.dirname(rel)
        sibs = sorted(f for f in (git(root, "ls-tree", "--name-only", base, (folder + "/") if folder else "") or "").split("\n")
                      if f.endswith(".html") and f != rel)
        tpl = sibs[0] if sibs else "aboutus.html"
    return at(root, base, tpl), tpl


# ---- paths -------------------------------------------------------------------------------------
def depth_prefix(rel):
    if rel in VIRTUAL_DEPTH:
        return VIRTUAL_DEPTH[rel]
    d = posixpath.dirname(rel)
    return "" if not d else "../" * len(d.split("/"))


SKIP_URL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#|\{|\$|<\?|%7B|\?)", re.I)


def resolve(rel_page, url):
    """Root-relative path a link on page `rel_page` points at, or None if not a local file link."""
    url = url.strip()
    if url.lower().startswith(LIVE.lower() + "/") or url.lower() == LIVE.lower():
        url = "/" + url[len(LIVE) + 1:]
    if not url or SKIP_URL.match(url):
        return None
    url = re.split(r"[?#]", url, 1)[0]
    if not url:
        return None
    if url.startswith("/"):
        path = url.lstrip("/")
    else:
        base = posixpath.dirname(rel_page)
        if rel_page in VIRTUAL_DEPTH:
            base = posixpath.normpath(posixpath.join(base, VIRTUAL_DEPTH[rel_page], "x/y"))
            base = posixpath.dirname(posixpath.dirname(base))
        path = posixpath.normpath(posixpath.join(base, url))
    if path.startswith(".."):
        return None
    return "" if path == "." else path


_BLOGS = {}


def exists(root, path):
    from urllib.parse import unquote
    path = unquote(path)
    full = os.path.join(root, path)
    if path == "" or os.path.isfile(full):
        return True
    if os.path.isdir(full):
        return any(os.path.isfile(os.path.join(full, i)) for i in ("index.html", "index.php"))
    if os.path.isfile(full + ".html") or os.path.isfile(full + ".php"):
        return True
    m = re.match(r"^(pools/)?blog/([^/]+)/?$", path)
    if m:
        key = (root, m.group(1) or "")
        if key not in _BLOGS:
            _BLOGS[key] = (read(root, key[1] + "php/blogdata.php") or "").lower()
        return m.group(2).lower() in _BLOGS[key]
    return False


ATTR_URL = re.compile(r'''\s(?:href|src|data-src|poster|data-bg|data-background|action)\s*=\s*["']([^"']+)["']''', re.I)
SRCSET = re.compile(r'''\s(?:srcset|data-srcset)\s*=\s*["']([^"']+)["']''', re.I)
CSS_URL = re.compile(r'''url\(\s*['"]?([^'")]+)['"]?\s*\)''', re.I)


def links(text):
    out = [m.group(1) for m in ATTR_URL.finditer(text)]
    for m in SRCSET.finditer(text):
        out += [p.strip().split(" ")[0] for p in m.group(1).split(",") if p.strip()]
    out += [m.group(1) for m in CSS_URL.finditer(text)]
    return out


def rewrite_paths(html, from_rel, to_rel):
    """Make a page's relative links work from a different folder (a copy at another depth)."""
    if posixpath.dirname(from_rel) == posixpath.dirname(to_rel):
        return html
    to_dir = posixpath.dirname(to_rel)

    def fix(url):
        target = resolve(from_rel, url)
        if target is None or url.startswith("/") or url.lower().startswith("http"):
            return url
        tail = url[len(re.split(r"[?#]", url, 1)[0]):]
        new = posixpath.relpath(target or ".", to_dir or ".")
        if new == ".":
            new = "./"
        elif (url.split("?")[0].split("#")[0].endswith("/") or not target) and not new.endswith("/"):
            new += "/"
        return new + tail

    def attr(m):
        return m.group(0).replace(m.group(1), fix(m.group(1)), 1)

    def srcset(m):
        parts = []
        for p in m.group(1).split(","):
            bits = p.strip().split(" ", 1)
            parts.append(" ".join([fix(bits[0])] + bits[1:]) if bits[0] else p)
        return m.group(0).replace(m.group(1), ", ".join(parts), 1)

    html = ATTR_URL.sub(attr, html)
    html = SRCSET.sub(srcset, html)
    return CSS_URL.sub(lambda m: m.group(0).replace(m.group(1), fix(m.group(1)), 1), html)


# ---- page parts ----------------------------------------------------------------------------------
def balanced(text, start_rx, tag):
    """(start, end) of the element opened by start_rx, matched to its own closing tag."""
    m = re.search(start_rx, text, re.I)
    if not m:
        return None
    rx = re.compile(r"<(/?)%s\b" % tag, re.I)
    depth, i = 0, m.start()
    for t in rx.finditer(text, m.start()):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return m.start(), text.index(">", t.start()) + 1
    return None


def nav_of(text):
    span = balanced(text, r'<div id="site-nav">', "div")
    return text[span[0]:span[1]] if span else None


def footer_of(text):
    m = re.search(r"<footer\b.*?</footer>", text, re.S | re.I)
    return m.group(0) if m else None


def forms_of(text):
    return re.findall(r"<form\b.*?</form>", text, re.S | re.I)


FORM_SCRIPT = "js/form-submit.js"
FORM_SUFFIXES = ("M2", "C1", "C2", "R", "")


def form_script(root):
    return read(root, FORM_SCRIPT) or ""


def form_ids(form):
    return re.findall(r'\sid\s*=\s*["\']([^"\']+)', form)


def form_key(form):
    m = re.search(r'<form\b[^>]*\sid\s*=\s*["\']([^"\']+)', form, re.I)
    return m.group(1) if m else None


def needed_by_script(ident, js):
    """True if the form-sending script looks for this id (directly, or as name + the form's suffix)."""
    if re.search(r"['\"]#?%s['\"]" % re.escape(ident), js):
        return True
    for suf in FORM_SUFFIXES:
        if suf and ident.endswith(suf):
            stem = ident[:-len(suf)]
            if stem and re.search(r"['\"]#?%s['\"]\s*\+" % re.escape(stem), js):
                return True
    return False


def form_area(text, form):
    """The form plus what sits right after it (the success / error messages often live there)."""
    i = text.find(form)
    return text[max(0, i - 400): i + len(form) + 1500] if i >= 0 else form


def form_problems(root, old, new, rel):
    """Forms that would stop sending enquiries. Returns (problems, notes for Kyle, things to tell the person).
    Only certain breakage is a problem; anything else is settled by a test send in the preview (site save asks
    for one whenever a form changed), because only running the form shows whether it still sends."""
    js = form_script(root)
    problems, notes, tells = [], [], []
    old_forms = {form_key(f): f for f in forms_of(old) if form_key(f)}
    new_forms = {form_key(f): f for f in forms_of(new) if form_key(f)}
    for key, oform in old_forms.items():
        if key not in new_forms:
            if needed_by_script(key, js) and key in re.sub(r"<form\b.*?</form>", "", new, flags=re.S | re.I):
                problems.append("the contact form '%s' lost its <form> wrapper; the sending script can't find it" % key)
            continue                                   # the form was removed: reported as 'fewer forms'
        nform = new_forms[key]
        old_ids = set(form_ids(form_area(old, oform)))
        new_ids = set(form_ids(form_area(new, nform))) | set(form_ids(new))
        gone = sorted(i for i in old_ids - new_ids if needed_by_script(i, js) or i.startswith("website_url"))
        if gone:
            tells.append("a field was taken out of a contact form on this page. That's fine if the person meant it; "
                         "the test send in the preview (site save asks for it) shows the form still sends")
            notes.append("contact form '%s' on %s: parts its sending script looks for are gone (%s)"
                         % (key, rel, ", ".join(gone[:6])))
        if re.search(r'type=["\']submit', oform, re.I) and not re.search(r'type=["\']submit|<button\b(?![^>]*type=["\']button)', nform, re.I):
            problems.append("the contact form '%s' has no send button any more" % key)
        old_names = set(re.findall(r'\sname\s*=\s*["\']([^"\']+)', oform))
        new_names = set(re.findall(r'\sname\s*=\s*["\']([^"\']+)', nform))
        if old_names - new_names:
            notes.append("contact form '%s' on %s: fields removed (%s)" % (key, rel, ", ".join(sorted(old_names - new_names))))
        if new_names - old_names:
            notes.append("contact form '%s' on %s: new fields (%s) - the sending script only sends the fields it "
                         "knows, so these reach the office only if js/form-submit.js sends them"
                         % (key, rel, ", ".join(sorted(new_names - old_names))))
        if squash(oform) != squash(nform) and not (old_names ^ new_names):
            notes.append("contact form '%s' on %s was restyled or reworded (fields the same) - worth one test "
                         "enquiry after it goes live" % (key, rel))
    for key in set(new_forms) - set(old_forms):
        if not needed_by_script(key, js):
            notes.append("a new form '%s' on %s: the sending script doesn't know it, so it sends nothing yet" % (key, rel))
    return problems, notes, tells


ENDPOINT = re.compile(r"""INTERCEPTOR_BASE\s*=\s*['"]([^'"]+)['"]""")


def script_syntax(root, rel):
    """A plain-language syntax problem in a JavaScript file, None if fine, '' if it can't be checked here."""
    import shutil
    path = os.path.join(root, rel)
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "--check", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0:
            return None
        msg = (r.stderr or r.stdout).strip().splitlines()
        where = next((l for l in msg if rel.split("/")[-1] in l), "")
        what = next((l for l in msg if "Error" in l), msg[-1] if msg else "")
        return "%s (%s)" % (what.strip(), where.strip().split(os.sep)[-1]) if where else what.strip()
    jsc = next((p for p in ("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc",
                            "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc") if os.path.exists(p)), None)
    if jsc and jsc_works(jsc):
        r = subprocess.run([jsc, "-e", "checkSyntax(%s)" % json.dumps(path)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return None if r.returncode == 0 and "Error" not in (r.stdout + r.stderr) else (r.stdout + r.stderr).strip()[:300]
    return ""


_JSC = {}


def jsc_works(jsc):
    """The Mac's JavaScript checker passes good code and fails bad code (else: can't check here)."""
    if jsc not in _JSC:
        import tempfile
        ok = False
        try:
            d = tempfile.mkdtemp()
            good, bad = os.path.join(d, "good.js"), os.path.join(d, "bad.js")
            open(good, "w").write("var a = [1, 2].map(function (x) { return x * 2 })\n")
            open(bad, "w").write("var a = (;\n")
            run = lambda f: subprocess.run([jsc, "-e", "checkSyntax(%s)" % json.dumps(f)], capture_output=True,
                                           text=True, timeout=10)
            g, b = run(good), run(bad)
            ok = g.returncode == 0 and "Error" not in (g.stdout + g.stderr) and \
                (b.returncode != 0 or "Error" in (b.stdout + b.stderr))
        except Exception:
            ok = False
        _JSC[jsc] = ok
    return _JSC[jsc]


def php_program(root):
    import shutil
    try:
        launch = json.load(open(os.path.join(root, ".claude", "launch.json"), encoding="utf-8"))
        return launch["configurations"][0]["runtimeExecutable"]
    except Exception:
        pass
    return CFG.get("php", {}).get("path") or shutil.which("php") or ""


def htaccess_problems(text):
    out = []
    opens = len(re.findall(r"^\s*<(?!/)(IfModule|Files|FilesMatch|Directory|IfDefine|Limit|LimitExcept|If|ElseIf|Else|RequireAll|RequireAny)\b",
                           text, re.M | re.I))
    closes = len(re.findall(r"^\s*</(IfModule|Files|FilesMatch|Directory|IfDefine|Limit|LimitExcept|If|ElseIf|Else|RequireAll|RequireAny)\s*>",
                            text, re.M | re.I))
    if opens != closes:
        out.append("a <...> block is opened %d time(s) but closed %d time(s): the whole site would answer with "
                   "an error" % (opens, closes))
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if re.match(r"(?i)RewriteRule\b", s) and len(s.split()) < 3:
            out.append("line %d: a redirect rule (RewriteRule) needs an address pattern and a target" % n)
        if re.match(r"(?i)Redirect(Match|Permanent)?\b", s) and len(s.split()) < 3:
            out.append("line %d: a redirect needs both the old and the new address" % n)
        if re.match(r"(?i)RewriteCond\b", s) and len(s.split()) < 3:
            out.append("line %d: a redirect condition (RewriteCond) is incomplete" % n)
        if re.search("[\u2018\u2019\u201c\u201d]", s):
            out.append("line %d: curly quotes - server rules need straight quotes" % n)
    return out[:5]


def code_findings(root, base, rel):
    """Scripts, PHP and server rules: still valid, still doing their job."""
    out = []
    new = read(root, rel)
    if new is None:
        return [("kyle", rel, "deleted %s" % rel)]
    old = at(root, base, rel)
    name = rel.rsplit("/", 1)[-1].lower()
    if rel.endswith(".js"):
        if ".min." in name:
            src = source_of_min(root, rel)
            if src and read(root, src) != new:
                out.append(("problem", rel, "this is the shrunk copy the pages load; edit %s instead (the editing "
                            "tools copy it across)" % src))
            return out
        bad = script_syntax(root, rel)
        if bad:
            out.append(("problem", rel, "the script has a typing mistake, so nothing in it would run: %s" % bad[:300]))
        elif bad == "":
            out.append(("tell", rel, "scripts can't be checked on this computer: open a page that uses it in the "
                        "preview and click its moving parts; site check then lists any script errors the preview saw"))
        if rel == FORM_SCRIPT:
            if old and ENDPOINT.search(old) and (not ENDPOINT.search(new) or ENDPOINT.search(new).group(1) != ENDPOINT.search(old).group(1)):
                out.append(("problem", rel, "the address the contact forms send enquiries to changed; enquiries would "
                            "no longer reach the office. Put INTERCEPTOR_BASE back"))
            out.append(("kyle", rel, "the contact-form sending script changed (it loads on every page with a form) - "
                        "send one real test enquiry after it goes live"))
            out.append(("tell", rel, "this script runs the contact form on every page that has one: tell the person "
                        "in one sentence that the change reaches all of them"))
        else:
            out.append(("kyle", rel, "script %s changed" % rel))
            out.append(("tell", rel, "this script may run on many pages: tell the person in one sentence that the change "
                        "reaches every page that uses it"))
        if has_min_copy(root, rel) and os.path.isfile(os.path.join(root, min_of(rel, root))) \
                and read(root, min_of(rel, root)) != new:
            out.append(("problem", rel, "the copy the pages load (%s) is not up to date: run site save so it is "
                        "copied across" % min_of(rel, root)))
    elif rel.endswith((".php", ".phtml")):
        php = php_program(root)
        if php:
            r = subprocess.run([php, "-l", os.path.join(root, rel)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode != 0:
                out.append(("problem", rel, "the PHP has a typing mistake, so the page would show an error: %s"
                            % (r.stdout or r.stderr).strip()[:300]))
        else:
            out.append(("tell", rel, "PHP can't be checked on this computer; GitHub checks it when it updates the show "
                        "site (site status shows its report)"))
        if not rel.endswith("blogdata.php"):
            out.append(("kyle", rel, "PHP file %s changed" % rel))
    elif name == ".htaccess":
        for p in htaccess_problems(new):
            out.append(("problem", rel, p))
        out.append(("tell", rel, "server rules (redirects, caching) apply to every page: after it is on the preview site, "
                    "open two or three pages there to make sure the site still answers"))
        out.append(("kyle", rel, "server rules (.htaccess) changed - a mistake here can take the whole site down; "
                    "worth a careful look"))
    return out


def squash(s):
    return [l.strip() for l in s.replace("\r", "").split("\n") if l.strip()]


def same_part(a, a_rel, b, b_rel):
    """Two copies of a shared part are the same, allowing for their pages being in different folders."""
    if a is None or b is None:
        return a is None and b is None
    if posixpath.dirname(a_rel) != posixpath.dirname(b_rel):
        a = rewrite_paths(a, a_rel, b_rel)
    return squash(a) == squash(b)


def expected_nav(root, rel, nav_html=None):
    nav_html = nav_html if nav_html is not None else read(root, "nav/nav.html")
    if nav_html is None:
        return None
    nav_html = nav_of(nav_html) or nav_html.strip()      # the block itself, without the file's last newline
    prefix = depth_prefix(rel)
    if not prefix:
        return nav_html

    def href(m):
        url = m.group(1)
        if re.match(r"https?://|#|mailto:|tel:|data:", url):
            return m.group(0)
        return 'href="%s"' % prefix if url == "./" else 'href="%s%s"' % (prefix, url)

    def src(m):
        url = m.group(1)
        return m.group(0) if re.match(r"https?://|data:", url) else 'src="%s%s"' % (prefix, url)
    return re.sub(r'src="([^"]+)"', src, re.sub(r'href="([^"]+)"', href, nav_html))


TRACKING = [
    ("Google Ads", re.compile(r"\bAW-\d{6,}")),
    ("Google Analytics", re.compile(r"\bG-[A-Z0-9]{6,}")),
    ("Google Tag Manager", re.compile(r"\bGTM-[A-Z0-9]{4,}")),
    ("Facebook pixel", re.compile(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d+)")),
    ("TikTok pixel", re.compile(r"ttq\.load\(\s*['\"]([A-Z0-9]+)")),
]


def tracking(text):
    found = set()
    for label, rx in TRACKING:
        for m in rx.finditer(text):
            found.add("%s (%s)" % (label, m.group(m.lastindex or 0)))
    return found


SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
STYLE_LINK = re.compile(r"<link\b[^>]*rel=[\"']stylesheet[\"'][^>]*>", re.I)


def scripts(text, rel):
    """(set of loaded script files, list of inline code) - structured data is not code."""
    files, inline = set(), []
    for m in SCRIPT_TAG.finditer(text):
        attrs, body = m.group(1), m.group(2)
        src = re.search(r"\bsrc\s*=\s*[\"']([^\"']+)", attrs, re.I)
        if src:
            target = resolve(rel, src.group(1))
            files.add(target if target is not None else re.split(r"[?#]", src.group(1))[0])
        elif "ld+json" not in attrs.lower() and body.strip():
            inline.append(re.sub(r"\s+", " ", body.strip()))
    return files, inline


def stylesheets(text, rel):
    out = set()
    for tag in STYLE_LINK.findall(text):
        href = re.search(r"href\s*=\s*[\"']([^\"']+)", tag, re.I)
        if href:
            target = resolve(rel, href.group(1))
            out.add(target if target is not None else re.split(r"[?#]", href.group(1))[0])
    return out


class TagCounter(HTMLParser):
    TAGS = {"div", "section", "main", "article", "aside", "header", "footer", "nav", "ul", "ol", "form",
            "table", "a", "button", "span", "h1", "h2", "h3", "h4", "h5", "h6", "picture", "figure"}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.opens, self.closes = {}, {}

    def handle_starttag(self, tag, attrs):
        if tag in self.TAGS:
            self.opens[tag] = self.opens.get(tag, 0) + 1

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in self.TAGS:
            self.closes[tag] = self.closes.get(tag, 0) + 1


def unbalanced(text):
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->", "", text, flags=re.S | re.I)
    body = re.sub(r"<\?php.*?\?>", "", body, flags=re.S)
    p = TagCounter()
    try:
        p.feed(body)
    except Exception:
        return {}
    return {t: p.opens.get(t, 0) - p.closes.get(t, 0) for t in TagCounter.TAGS
            if p.opens.get(t, 0) != p.closes.get(t, 0)}


def json_ld(text):
    """(blocks that are not valid JSON, star-rating fields present)."""
    bad, ratings = 0, 0
    for m in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", text, re.S | re.I):
        try:
            json.loads(m.group(1))
        except ValueError:
            bad += 1
        ratings += len(re.findall(r'"(?:aggregateRating|ratingValue|reviewCount)"', m.group(1)))
    return bad, ratings


def head_value(text, rx):
    m = re.search(rx, text, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def title_of(text):
    return head_value(text, r"<title[^>]*>(.*?)</title>")


def description_of(text):
    return head_value(text, r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)')


def canonical_of(text):
    return head_value(text, r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)')


def page_url(rel):
    if rel == "index.html" or rel.endswith("/index.html"):
        return "%s/%s" % (LIVE, rel[:-len("index.html")])
    return "%s/%s" % (LIVE, rel)


def set_page_address(text, rel):
    """Point a page's canonical, og:url and twitter:url at its own address (adds a canonical if missing)."""
    url = page_url(rel)
    text = re.sub(r"""(<link\s+rel=["']canonical["']\s+href=["'])[^"']*""", lambda m: m.group(1) + url, text, flags=re.I)
    text = re.sub(r"""(<meta\s+(?:property|name)=["'](?:og|twitter):url["']\s+content=["'])[^"']*""",
                  lambda m: m.group(1) + url, text, flags=re.I)
    if not canonical_of(text):
        m = re.search(r"([ \t]*)<title\b.*?</title>(\r?\n)?", text, re.S | re.I)
        if m:
            nl = m.group(2) or "\n"
            text = text[:m.end()] + '%s<link rel="canonical" href="%s">%s' % (m.group(1), url, nl) + text[m.end():]
    return text


def paragraphs(text):
    return {re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", p)).strip()
            for p in re.findall(r"<p\b[^>]*>(.*?)</p>", text, re.S | re.I)} - {""}


# ---- CSS -----------------------------------------------------------------------------------------
def strip_css_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def css_syntax(css):
    """Plain-language syntax problem, or None."""
    rest = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if "/*" in rest:
        at = css.find(rest[rest.index("/*"):][:40]) if rest[rest.index("/*"):][:40] else -1
        where = (" (line %d)" % (css[:at].count("\n") + 1)) if at >= 0 else ""
        return "a comment is opened (/*) but never closed (*/)%s, so everything after it is ignored" % where
    body = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', strip_css_comments(css))
    depth = 0
    for ch in body:
        depth += 1 if ch == "{" else -1 if ch == "}" else 0
        if depth < 0:
            return "there is a closing } with no matching {"
    if depth:
        return "%d { %s never closed, so the rules after it are ignored" % (depth, "is" if depth == 1 else "are")
    return None


def css_rules(css):
    """{(context, selector, property: value)} for every declaration (context = the @media line)."""
    css = strip_css_comments(css)
    out = set()

    def walk(chunk, context):
        i = 0
        while i < len(chunk):
            j = chunk.find("{", i)
            if j < 0:
                return
            head = chunk[i:j].strip().split(";")[-1].strip()
            depth, k = 1, j + 1
            while k < len(chunk) and depth:
                depth += 1 if chunk[k] == "{" else -1 if chunk[k] == "}" else 0
                k += 1
            inner = chunk[j + 1:k - 1]
            if head.startswith("@media") or head.startswith("@supports") or head.startswith("@layer"):
                walk(inner, re.sub(r"\s+", " ", head))
            elif not head.startswith("@"):
                for sel in head.split(","):
                    sel = re.sub(r"\s+", " ", sel).strip()
                    for decl in inner.split(";"):
                        if ":" in decl:
                            prop, val = decl.split(":", 1)
                            out.add((context, sel, "%s: %s" % (prop.strip().lower(), re.sub(r"\s+", " ", val.strip()))))
            i = k
    walk(css, "")
    return out


def tokens(selector):
    """The #ids, .classes and element names a selector uses."""
    sel = re.sub(r"\[[^\]]*\]|::?[\w-]+(\([^)]*\))?", " ", selector)
    ids = set(re.findall(r"#([\w-]+)", sel))
    classes = set(re.findall(r"\.([\w-]+)", sel))
    elements = set(re.findall(r"(?:^|[\s>+~])([a-zA-Z][\w-]*)", sel))
    return ids, classes, elements


def part_tokens(*parts):
    ids, classes = set(), set()
    for p in parts:
        if not p:
            continue
        ids |= set(re.findall(r'\sid=["\']([^"\']+)', p))
        for c in re.findall(r'\sclass=["\']([^"\']+)', p):
            classes |= set(c.split())
    return ids, classes


SHARED_ELEMENTS = {"nav", "footer", "form", "input", "select", "textarea", "label", "header"}
HIDING = re.compile(r"^(display: none|visibility: hidden|opacity: 0(\.0+)?|pointer-events: none)\b", re.I)


def page_style_problems(old, new, rel):
    """Added <style> rules that would restyle the menu, footer or forms on this page."""
    def styles(t):
        t = t or ""
        for part in (nav_of(t), footer_of(t)):
            if part:
                t = t.replace(part, "")
        return "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style>", t, re.S | re.I))
    added = css_rules(styles(new)) - css_rules(styles(old))
    if not added:
        return []
    nav, foot, forms = nav_of(new), footer_of(new), forms_of(new)
    shared_ids, shared_classes = part_tokens(nav, foot, *forms)
    rest = new
    for p in [nav, foot] + forms:
        if p:
            rest = rest.replace(p, "")
    own_ids, own_classes = part_tokens(rest)
    bad = []
    for context, sel, decl in sorted(added):
        if sel.startswith((":root", "@")) or not sel:
            continue
        ids, classes, elements = tokens(sel)
        anchors = (ids - shared_ids) | (classes - shared_classes)
        exclusive = (ids & (shared_ids - own_ids)) | (classes & (shared_classes - own_classes))
        if exclusive or "site-nav" in ids or (elements & SHARED_ELEMENTS and not anchors):
            bad.append((sel, "it styles the menu, footer or a contact form on this page only, so this page will look "
                             "different from the others there"))
        elif not anchors:
            bad.append((sel, "it is not tied to this page's own sections, so it also restyles the menu, footer "
                             "and contact form on this page"))
    seen, out = set(), []
    for sel, why in bad:
        if sel not in seen:
            seen.add(sel)
            out.append("the page style rule '%s': %s. To style only the page's own sections, give them a class and "
                       "write the rule for that class (e.g. .my-section %s)" % (sel, why, sel.split(" ")[-1]))
    return out[:6]


def shared_tokens(root):
    """#ids and .classes that live only in the menu, footer and contact forms (from nav.html, the
    footer source and the contact form on the contact page)."""
    parts = [read(root, "nav/nav.html"), read(root, "footer/footer.html")]
    contact = read(root, "contact.html") or ""
    parts += forms_of(contact)
    return part_tokens(*parts)


def stylesheet_findings(root, base, rel):
    """Problems and reach of an edited sitewide stylesheet."""
    new = read(root, rel)
    if new is None:
        return [("problem", rel, "the stylesheet was deleted; put it back with site undo-file --from-start %s" % rel)]
    out = []
    syntax = css_syntax(new)
    if syntax and css_syntax(at(root, base, rel) or "") and css_syntax(at(root, base, rel) or "").split(" (line")[0] == syntax.split(" (line")[0]:
        syntax = None                             # the same slip was there before this change: not the person's
        out.append(("problem", rel, "%s (stylesheet %s)" % (syntax, rel)))
        return out
    old = at(root, base, rel) or ""
    added = css_rules(new) - css_rules(old)
    removed = css_rules(old) - css_rules(new)
    ids, classes = shared_tokens(root)
    hide = sorted({sel for _, sel, decl in added if HIDING.match(decl) and
                   (tokens(sel)[0] & ids or tokens(sel)[1] & classes or tokens(sel)[2] & SHARED_ELEMENTS)})
    if hide:
        out.append(("problem", rel, "these stylesheet rules would hide or disable part of the menu, footer or a "
                    "contact form on every page, so visitors could not get around or send enquiries: %s. Take that "
                    "part out, or hide only the one piece the person means" % ", ".join(hide[:4])))
    touched, broad = set(), False
    for _, sel, _ in added | removed:
        ids, classes, _ = tokens(sel)
        touched |= classes
        broad = broad or (not ids and not classes)          # e.g. "h2 { }": every page that loads the sheet
    if touched or broad:
        pages = pages_using(root, None if broad else touched, rel)
        if pages:
            sample = ", ".join(sorted(pages)[:3])
            out.append(("tell", rel, "this stylesheet change reaches %d page%s (for example %s): offer to show one or two "
                        "of them in the preview before sending" % (len(pages), "" if len(pages) == 1 else "s", sample)))
            out.append(("kyle", rel, "this stylesheet change reaches %d page%s (e.g. %s)"
                        % (len(pages), "" if len(pages) == 1 else "s", sample)))
    if os.path.isfile(os.path.join(root, min_of(rel, root))) and read(root, min_of(rel, root)) != new:
        out.append(("problem", rel, "the copy the pages load (%s) is not up to date: run site save so it is copied "
                    "across" % min_of(rel, root)))
    out.append(("kyle", rel, "sitewide stylesheet %s changed (GitHub minifies it when uploading and points every page at "
                "the new version)" % rel))
    return out


def all_pages(root):
    for folder, dirs, files in os.walk(root):
        rel_dir = os.path.relpath(folder, root).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith((".html", ".php")) and ".min." not in f:
                yield rel_dir + f


def pages_using(root, classes, stylesheet):
    """Pages that load the stylesheet (directly or via its .min copy) and use one of the classes
    (classes=None: every page that loads it)."""
    sheet = re.compile(r"""["'/]%s\.(?:min\.)?css""" % re.escape(posixpath.basename(stylesheet)[:-4]))
    folder = posixpath.dirname(stylesheet) + "/"
    found = set()
    rx = re.compile(r'class=["\'][^"\']*\b(?:%s)\b' % "|".join(re.escape(c) for c in sorted(classes)[:200])) if classes else None
    for rel in all_pages(root):
        if not rel.endswith(".html"):
            continue
        text = read(root, rel) or ""
        if not any(folder in m.string[max(0, m.start() - 80):m.end()] for m in sheet.finditer(text)):
            continue
        if rx is None or rx.search(text):
            found.add(rel)
    return found


# ---- scripts that drive interactive parts ----------------------------------------------------------
JS_SELECTORS = re.compile(r"""(?:getElementById|getElementsByClassName|querySelector(?:All)?|closest|\$|jQuery)\(\s*['"]([^'"]+)['"]""")


def script_hooks_in(code):
    ids, classes = set(), set()
    for m in JS_SELECTORS.finditer(code):
        s = m.group(1)
        if "getElementById" in code[max(0, m.start() - 20):m.start() + 16] and not s.startswith(("#", ".")):
            ids.add(s)
            continue
        i, c, _ = tokens(s)
        ids |= i
        classes |= c
    return ids, classes


def script_hooks(root, text, rel):
    """#ids and .classes the page's own scripts look for."""
    files, inline = scripts(text, rel)
    code = "\n".join(inline)
    for f in files:
        if f and not re.match(r"^(?:[a-z]+:|//)", f, re.I) and f.endswith(".js") and os.path.isfile(os.path.join(root, f)):
            code += "\n" + (read(root, f) or "")
    ids, classes = set(), set()
    for m in JS_SELECTORS.finditer(code):
        s = m.group(1)
        if "getElementById" in code[max(0, m.start() - 20):m.start() + 16] and not s.startswith(("#", ".")):
            ids.add(s)
            continue
        i, c, _ = tokens(s)
        ids |= i
        classes |= c
    return ids, classes


# ---- the checks ------------------------------------------------------------------------------------
VERSION_Q = re.compile(r"\?(?:v|version)=[^\"'&\s>]+")


def page_findings(root, base, rel, quick=False, nav_changed=False):
    new = read(root, rel)
    if new is None:
        return []                                     # a deleted page: the changes list shows it
    old, source = baseline(root, base, rel)
    if old is not None and VERSION_Q.sub("", old) == VERSION_Q.sub("", new):
        return []                                     # only a ?version= bump (site save does those)
    is_new = at(root, base, rel) is None
    out = []

    def problem(text):
        out.append(("problem", rel, text))

    exp = expected_nav(root, rel)
    nav = nav_of(new)
    if old is not None and nav_of(old) is not None and nav is None:
        problem("the menu is missing from the page (put back the whole <div id=\"site-nav\"> block)")
    elif nav is not None and exp is not None and squash(nav) != squash(exp) and (
            nav_changed or old is None or nav_of(old) is None
            or not same_part(nav_of(old), source, nav, rel)):
        # (a page whose menu is just as it was before this change is left alone, even if it differs
        # slightly from nav/nav.html - only a menu this change touched has to match)
        problem("the menu on this page is not the same as everyone else's. Menu changes are made in nav/nav.html "
                "and copied to every page with site menu - put this page's menu back to match (site menu does it)")
    if old is None:
        return out
    # Only the menu changed (site menu): nothing else to look at.
    old_nav = nav_of(old)
    if not is_new and old_nav is not None and nav is not None and old.replace(old_nav, "") == new.replace(nav, ""):
        return out

    lost = sorted(tracking(old) - tracking(new))
    if lost:
        problem("tracking tags are missing (%s): they record visits and ad results, so they must stay exactly "
                "as they were in <head> and right after <body>" % ", ".join(lost))
    if footer_of(old) is not None and footer_of(new) is None:
        out.append(("tell", rel, "the footer (contact details, links at the bottom) is gone from this page; make sure "
                    "the person meant that"))
        out.append(("kyle", rel, "footer removed from the page"))
    elif not same_part(footer_of(old), source, footer_of(new), rel):
        out.append(("kyle", rel, "the footer was changed on this page (every page carries its own copy)"))
    old_forms, new_forms = forms_of(old), forms_of(new)
    probs, notes, tells = form_problems(root, old, new, rel)
    for p in probs:
        problem(p)
    for n in notes:
        out.append(("kyle", rel, n))
    for t in tells:
        out.append(("tell", rel, t))
    if len(new_forms) < len(old_forms):
        out.append(("tell", rel, "the page has %d contact form%s fewer than before; make sure the person meant to "
                    "remove it (people can still reach the office from the menu's contact page)"
                    % (len(old_forms) - len(new_forms), "" if len(old_forms) - len(new_forms) == 1 else "s")))
        out.append(("kyle", rel, "%d contact form%s removed from the page" % (
            len(old_forms) - len(new_forms), "" if len(old_forms) - len(new_forms) == 1 else "s")))

    old_js, old_inline = scripts(old, source)
    new_js, new_inline = scripts(new, rel)
    new_tokens = part_tokens(new)
    for f in sorted(old_js - new_js):
        base_name = (f or "").rsplit("/", 1)[-1].lower()
        if re.search(r"jquery|bootstrap|form-submit|nav-loader|gtag|googletagmanager|fbevents|analytics", base_name):
            problem("the page no longer loads %s, which the menu, contact forms or visit tracking rely on. Put its "
                    "<script> line back" % f)
            continue
        code = read(root, f) if f and not re.match(r"^(?:[a-z]+:|//)", f, re.I) else None
        still = set()
        if code:
            hooks = script_hooks_in(code)
            still = (hooks[0] & new_tokens[0]) | (hooks[1] & new_tokens[1])
        if still:
            problem("the page no longer loads %s, but still has the parts it runs (%s): put its <script> line back, "
                    "or remove those parts too" % (f, ", ".join(sorted(still)[:4])))
        else:
            out.append(("kyle", rel, "the page no longer loads %s" % f))
    for f in sorted(new_js - old_js):
        if f and not re.match(r"^(?:[a-z]+:|//)", f, re.I) and not exists(root, f):
            problem("the page loads a script that does not exist: %s" % f)
        elif not f or re.match(r"^(?:[a-z]+:|//)", f, re.I):
            out.append(("kyle", rel, "the page now loads an outside script: %s" % (f or "?")))
        else:
            out.append(("kyle", rel, "the page now loads %s" % f))
    added_inline = [c for c in new_inline if c not in old_inline]
    if added_inline:
        out.append(("tell", rel, "new script code was written into the page: open it in the preview and try what it "
                    "does; site check lists any script errors the preview saw"))
        out.append(("kyle", rel, "%d new piece%s of script code written into the page"
                    % (len(added_inline), "" if len(added_inline) == 1 else "s")))
    gone_css = stylesheets(old, source) - stylesheets(new, rel)
    if gone_css:
        problem("stylesheets the page needs were removed: %s. Put those <link> lines back"
                % ", ".join(sorted(gone_css)))

    old_links = {resolve(source, u) for u in links(old)} - {None}
    broken = []
    for u in links(new):
        target = resolve(rel, u)
        if target is None or target in old_links:
            continue
        if not exists(root, target):
            broken.append(u)
    if broken:
        problem("these links, photos or files on the page lead nowhere: %s. Fix the address (site photo find "
                "\"<words>\" finds photos on the site) or take it out" % ", ".join(sorted(set(broken))[:8]))

    before, after = unbalanced(old), unbalanced(new)
    worse = sorted(t for t in after if abs(after[t]) > abs(before.get(t, 0)))
    if worse:
        problem("some tags are no longer closed properly (%s). A missing or extra closing tag pushes everything "
                "below it out of place: compare with how the section looked before and fix it"
                % ", ".join("<%s>: %+d" % (t, after[t] - before.get(t, 0)) for t in worse))

    bad_old, rate_old = json_ld(old)
    bad_new, rate_new = json_ld(new)
    if bad_new > bad_old:
        problem("the structured data for Google (application/ld+json) is no longer valid JSON - check commas and "
                "quotes in the part that changed")
    if rate_new > rate_old:
        problem("star ratings or review counts were added to the structured data; Google treats self-made "
                "ratings as spam - take them out")
    h1 = len(re.findall(r"<h1\b", new, re.I))
    if h1 != 1 and len(re.findall(r"<h1\b", old, re.I)) == 1:
        out.append(("kyle", rel, "the page now has %d main headings (<h1>); one is best for Google" % h1))

    for p in page_style_problems(old, new, rel):
        out.append(("tell", rel, p + ". If the person did mean to restyle that part on this page only, that's fine"))

    ids, classes = script_hooks(root, old, source)
    ids -= {i for f in forms_of(old) for i in form_ids(form_area(old, f))}     # forms: reported above
    new_ids, new_classes = part_tokens(new)
    old_ids, old_classes = part_tokens(old)
    gone = sorted(["#" + i for i in (ids & old_ids) - new_ids] + ["." + c for c in (classes & old_classes) - new_classes])
    if gone:
        out.append(("tell", rel, "the page's scripts look for %s, which %s no longer on the page. If the person "
                    "removed that part on purpose (a gallery, FAQ, video...), fine; if not, put it back. Check "
                    "the page's moving parts in the preview" % (", ".join(gone[:6]), "is" if len(gone) == 1 else "are")))
        out.append(("kyle", rel, "scripts on the page look for %s, now gone from it (a removed section?) - worth a "
                    "click-through" % ", ".join(gone[:6])))

    if is_new and not quick:
        url = page_url(rel)
        canon = canonical_of(new)
        if canon != url:
            problem("the page's address for Google (<link rel=\"canonical\">) says %s; it must be %s"
                    % (canon or "nothing", url))
        for prop in ("og:url", "twitter:url"):
            v = head_value(new, r'<meta\s+(?:property|name)=["\']%s["\']\s+content=["\']([^"\']+)' % prop)
            if v and v != url:
                problem("%s still points at %s; it must be %s" % (prop, v, url))
        if not title_of(new) or title_of(new) == title_of(old):
            problem("the new page still has the copied page's title for Google (<title>): write its own")
        if not description_of(new) or description_of(new) == description_of(old):
            problem("the new page still has the copied page's description for Google (meta description): write its own")
        sitemap = read(root, "sitemap.xml") or ""
        if url not in sitemap and "noindex" not in new.lower():
            problem("the new page is not in sitemap.xml (site new-page adds it)")
        left = paragraphs(old) & paragraphs(new)
        if paragraphs(new) and len(left) > 0.5 * len(paragraphs(new)):
            out.append(("tell", rel, "%d of the new page's paragraphs are still word for word the same as on %s "
                        "(the page it was copied from). Make sure that is what the person wants" % (len(left), source)))
            out.append(("kyle", rel, "new page copied from %s; %d paragraph%s still the same as there"
                        % (source, len(left), "" if len(left) == 1 else "s")))
        else:
            out.append(("kyle", rel, "new page, copied from %s" % source))
    return out


def nav_findings(root, base):
    out = []
    new = read(root, "nav/nav.html")
    old = at(root, base, "nav/nav.html")
    if new is None:
        return [("problem", "nav/nav.html", "the menu file was deleted; put it back with site undo-file --from-start nav/nav.html")]
    broken = sorted({u for u in links(new) if resolve("index.html", u) is not None
                     and not exists(root, resolve("index.html", u))})
    if broken:
        out.append(("problem", "nav/nav.html", "menu links that lead nowhere: %s" % ", ".join(broken[:8])))
    before, after = unbalanced(old or ""), unbalanced(new)
    worse = sorted(t for t in after if abs(after[t]) > abs(before.get(t, 0)))
    if worse:
        out.append(("problem", "nav/nav.html", "tags in the menu are no longer closed properly (%s)"
                    % ", ".join("<%s>" % t for t in worse)))
    loader_ids, loader_classes = set(), set()
    for js in ("nav/nav-loader.js",):
        for m in JS_SELECTORS.finditer(read(root, js) or ""):
            i, c, _ = tokens(m.group(1) if m.group(1)[0] in "#." else "#" + m.group(1))
            loader_ids |= i
            loader_classes |= c
    o_ids, o_classes = part_tokens(old or "")
    n_ids, n_classes = part_tokens(new)
    gone = sorted(["#" + i for i in (loader_ids & o_ids) - n_ids] + ["." + c for c in (loader_classes & o_classes) - n_classes])
    if gone:
        out.append(("problem", "nav/nav.html", "the menu's script needs %s, which %s gone from the menu, so the "
                    "drop-downs or the phone menu would stop working. Keep those names on the same kind of element"
                    % (", ".join(gone[:6]), "is" if len(gone) == 1 else "are")))
    stale = [rel for rel in all_pages(root) if nav_of(read(root, rel) or "") is not None
             and squash(nav_of(read(root, rel))) != squash(expected_nav(root, rel, new))]
    if stale:
        out.append(("problem", "nav/nav.html", "the new menu is not on every page yet (%d page%s still show the old "
                    "one, e.g. %s): run site menu" % (len(stale), "" if len(stale) == 1 else "s", stale[0])))
    out.append(("tell", "nav/nav.html", "the menu is on every page, so this change touches all of them: offer to "
                "show the menu in the preview on a phone-sized screen too"))
    out.append(("kyle", "nav/nav.html", "the menu changed and was copied onto every page (site menu); menu links "
                "all lead to real pages"))
    return out


def findings(root, only=None, quick=False, base=None):
    """Every finding for the edits since `base` (default: the shared copy as last saved), or just the files in `only`."""
    base = base or fork_point(root)
    files = only if only is not None else changed_files(root, base)
    out = []
    nav_changed = "nav/nav.html" in (files if only is None else changed_files(root, base))
    if nav_changed and only is None:
        out += nav_findings(root, base)
    for rel in files:
        name = rel.rsplit("/", 1)[-1].lower()
        if rel.endswith(".min.css"):
            src = source_of_min(root, rel)
            if src and os.path.isfile(os.path.join(root, rel)) and read(root, src) != read(root, rel):
                out.append(("problem", rel, "this is the shrunk copy the pages load; edit %s instead (the editing "
                            "tools copy it across)" % src))
            continue
        if is_style_source(rel) or (rel.endswith(".css") and has_min_copy(root, rel)):
            out += stylesheet_findings(root, base, rel)
        elif rel.endswith((".js", ".phtml")) or name == ".htaccess" or (rel.endswith(".php") and not quick):
            out += code_findings(root, base, rel)
            if rel.endswith(".php") and not rel.endswith("blogdata.php") and only is None:
                new = read(root, rel) or ""
                nav = nav_of(new)
                old_nav = nav_of(at(root, base, rel) or "")
                if nav is not None and squash(nav) != squash(expected_nav(root, rel) or "") and (
                        nav_changed or old_nav is None or squash(old_nav) != squash(nav)):
                    out.append(("problem", rel, "the menu in %s does not match nav/nav.html: run site menu" % rel))
        elif rel.endswith(".html") and not rel.startswith(("nav/", "new-website/")) and ".min." not in rel:
            out += page_findings(root, base, rel, quick, nav_changed)
    return out


def menu_only_change(root, rel):
    """True if a (shared) page differs from the last save only by carrying the current menu."""
    new = read(root, rel)
    old = at(root, "HEAD", rel)
    if new is None or old is None:
        return False
    nav, old_nav = nav_of(new), nav_of(old)
    exp = expected_nav(root, rel)
    return (nav is not None and old_nav is not None and exp is not None and squash(nav) == squash(exp)
            and old.replace(old_nav, "") == new.replace(nav, ""))


def generated_copy_ok(root, rel):
    """A .min stylesheet that is an exact copy of its edited source (site save writes these)."""
    if ".min." not in rel:
        return False
    src = source_of_min(root, rel)
    return bool(src) and os.path.isfile(os.path.join(root, src)) and read(root, src) == read(root, rel)


def allowed_shared_change(root, rel):
    """A change to a normally protected file that the editing tools make on purpose."""
    return generated_copy_ok(root, rel) or menu_only_change(root, rel)


def report(items):
    lines = []
    for level in ("problem", "tell", "kyle"):
        for lv, f, text in items:
            if lv == level:
                lines.append("%s: %s: %s" % ({"problem": "PROBLEM", "tell": "TELL THE PERSON", "kyle": "FOR KYLE"}[level], f, text))
    return lines


if __name__ == "__main__":
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    only = sys.argv[2:] or None
    print("\n".join(report(findings(root, only))) or "All checks passed.")
