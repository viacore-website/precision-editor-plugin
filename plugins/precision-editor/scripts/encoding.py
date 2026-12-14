"""Checks shared by the Edit/Write hook and the after-Bash check:
- special-character damage (stars, check marks, accents, curly quotes turned into garbage or "?");
- edits to the menu inside a page (the menu is nav/nav.html, copied onto every page), and the business
  details in structured data), which only Kyle changes.
"""
import json
import re
import subprocess

TEXT = (".html", ".htm", ".php", ".xml", ".txt", ".json", ".md", ".css", ".js", ".svg")
MOJIBAKE = {"Ã": "A-tilde", "â€": "a-circumflex + euro sign",
            "Â ": "A-circumflex + space", "�": "replacement-character box"}


def saved_text(root, rel):
    r = subprocess.run(["git", "-C", root, "show", "HEAD:" + rel], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def problems(root, rel, path):
    """Plain-language problems with the file's special characters compared with the last save."""
    if not rel.lower().endswith(TEXT):
        return []
    raw = open(path, "rb").read()
    try:
        new = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return ["it is no longer valid UTF-8 text (byte %d), so special characters will show as garbage" % e.start]
    old = saved_text(root, rel)
    if not old:
        # A new page made with site new-page: compare with the page it was copied from.
        import health
        tpl = health.templates(root).get(rel)
        old = saved_text(root, tpl) if tpl else ""
    if not old:
        return []          # a new file with nothing to compare against
    found = []
    for m, label in MOJIBAKE.items():
        if new.count(m) > old.count(m):
            found.append("garbled characters (%s) appeared" % label)
    non_ascii_old = sum(1 for c in old if ord(c) > 127)
    non_ascii_new = sum(1 for c in new if ord(c) > 127)
    if non_ascii_old - non_ascii_new >= 3 and new.count("?") > old.count("?"):
        found.append("%d special characters (stars, check marks, accented letters, curly quotes) disappeared "
                     "and question marks appeared instead" % (non_ascii_old - non_ascii_new))
    return found


BLOCKS = [
    ("the menu", re.compile(r"<nav\b(?![^>]*(?:readcrumb))[^>]*>.*?</nav>", re.S | re.I)),
]
BUSINESS_TYPES = {"LocalBusiness", "Organization", "HomeAndConstructionBusiness", "GeneralContractor",
                  "LandscapingBusiness", "ProfessionalService"}
BUSINESS_FIELDS = ("name", "telephone", "email", "address", "url", "logo", "sameAs", "openingHours",
                   "openingHoursSpecification")


def _squash(s):
    return re.sub(r"\s+", " ", s).strip()


def _business(text):
    """The business details in every structured-data block, as comparable JSON text."""
    out = []
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', text, re.S | re.I):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                kind = node.get("@type")
                kinds = set(kind) if isinstance(kind, list) else {kind}
                if kinds & BUSINESS_TYPES:
                    out.append(json.dumps({k: node.get(k) for k in BUSINESS_FIELDS if k in node}, sort_keys=True))
                stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
    return out


def _menu_matches_source(root, rel, text):
    """The page's menu is exactly nav/nav.html (copied by `site menu`)."""
    import health
    nav, exp = health.nav_of(text), health.expected_nav(root, rel)
    return nav is not None and exp is not None and health.squash(nav) == health.squash(exp)


def shared_block_changes(root, rel, path):
    """Which shared parts of a page were edited since the last save (empty for new pages)."""
    if not rel.lower().endswith((".html", ".htm")) or rel.startswith("nav/"):     # nav/nav.html IS the menu
        return []
    old = saved_text(root, rel)
    if not old:
        return []
    try:
        new = open(path, encoding="utf-8").read()
    except (UnicodeDecodeError, OSError):
        return []
    changed = []
    for label, rx in BLOCKS:
        if [_squash(b) for b in rx.findall(old)] != [_squash(b) for b in rx.findall(new)]:
            if label == "the menu" and _menu_matches_source(root, rel, new):
                continue
            changed.append(label)
    return changed


def business_changed(root, rel, path):
    """The business details (name, phone, address, hours) in the page's structured data changed."""
    if not rel.lower().endswith((".html", ".htm")):
        return False
    old = saved_text(root, rel)
    if not old:
        return False
    try:
        new = open(path, encoding="utf-8").read()
    except (UnicodeDecodeError, OSError):
        return False
    return _business(old) != _business(new)
