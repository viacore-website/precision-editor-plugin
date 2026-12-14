"""PreToolUse (Bash): in the website folder, git may only LOOK; every change goes through `site`.

The `site` command (bin/site) does start/save/show/send/undo the same safe way every time, so
raw git that changes things (commit, push, reset, rebase, rm, ...) is refused with a pointer to
the right `site` step. Read-only git (status, diff, log, show, ...) and setup's clone/config pass.
Deleting whole folders is refused too.
"""
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, hook_input, site_root, deny, is_protected, why_protected  # noqa: E402

# What setup needs. Looking around with git (status, diff, log, fetch, branch...) is answered by
# `site status` / `site changes` / `site check` instead: those never pop up an "Allow?" box for the
# person, while a hand-built git pipeline does.
READ_ONLY = {"ls-remote", "rev-parse", "help", "version", "clone", "credential-manager", "check-ignore"}
LOOKING = {
    "status", "diff", "log", "show", "ls-files", "ls-tree", "grep", "rev-list", "merge-base", "cat-file",
    "blame", "describe", "shortlog", "fetch", "count-objects", "for-each-ref", "name-rev", "whatchanged",
    "branch", "reflog", "stash",
}
LOOK_INSTEAD = ("Use the site command instead, so the person never gets an 'Allow?' box: `site status` (where "
                "things stand, what Kyle did), `site changes` (what this change does, page by page, before -> "
                "after, and its saves), `site check` (does everything still work? colleagues on the same pages?), `site find "
                "\"<words>\"` (where words appear). If none of these answers it, skip the check.")
SITE_STEPS = ("use the site command instead: site start / switch / save / show / golive / note / "
              "undo-file / undo-unsaved / undo-last-save / cancel (run 'site' alone to list them)")

data = hook_input()
cfg = config()
cmd = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
if not site_root(cwd) and cfg.get("folder", "precision-website") not in cmd:
    sys.exit(0)


def words_of(segment):
    try:
        lexer = shlex.shlex(segment, posix=True, punctuation_chars="<>")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = segment.split()
    out, skip = [], False
    for t in tokens:
        if skip:
            skip = False
            continue
        if re.fullmatch(r"\d*[<>]+&?\d*-?", t):       # 2>&1, >, >>, <, 2>
            skip = not re.search(r"&\d", t)              # "> file": the next word is the file
            continue
        out.append(t)
    return out


def check_git(words):
    i = 1
    while i < len(words) and words[i].startswith("-"):       # git's own options: -C dir, -c k=v
        if words[i] in ("--version", "--help"):
            return
        i += 2 if words[i] in ("-C", "-c") else 1
    sub = words[i] if i < len(words) else ""
    rest = words[i + 1:]
    if sub in READ_ONLY:
        return
    if sub in LOOKING and not (sub == "branch" and any(r in ("-d", "-D", "-m", "-M", "--delete", "--move", "-f", "--force") for r in rest))             and not (sub == "stash" and rest[:1] not in ([], ["list"], ["show"])):
        deny(LOOK_INSTEAD)
    if sub == "branch" and not any(r in ("-d", "-D", "-m", "-M", "-c", "-C", "--delete", "--move", "--copy", "-f", "--force") for r in rest) \
            and ("--list" in rest or "-l" in rest or all(r.startswith("-") for r in rest)
                 or any(r.split("=")[0] in ("--contains", "--no-contains", "--merged", "--no-merged", "--points-at") for r in rest)):
        return                                                # listing branches
    if sub == "remote" and (not rest or rest[0] in ("-v", "get-url", "show")):
        return
    if sub == "config" and (not rest or "--get" in rest or "--list" in rest or "-l" in rest
                            or any(r in ("user.name", "user.email", "pull.ff") for r in rest)):
        return
    if sub == "reflog" and rest[:1] in ([], ["show"]):
        return
    if sub == "stash" and rest[:1] in (["list"], ["show"]):
        return
    deny("'git %s' changes the website copy directly; %s. Explain what you are doing to the person in plain "
         "words, not in git terms." % (sub or "", SITE_STEPS))


def check(command, depth=0):
  for segment in re.split(r"&&|\|\||;|\||\n|\$\(|`|\(|\)", command):
      words = words_of(segment.strip())
      while words and (words[0] in ("sudo", "command", "exec", "env", "time", "nohup", "do", "then", "else",
                                    "elif", "if", "while", "until", "!", "{") or "=" in words[0] and not words[0].startswith("-")):
          words = words[1:]
      if not words:
          continue
      prog = os.path.basename(words[0])
      if prog in ("sh", "bash", "zsh", "dash") and "-c" in words and depth < 3:
          i = words.index("-c")
          if i + 1 < len(words):
              check(words[i + 1], depth + 1)
          continue
      if prog == "eval" and depth < 3:
          check(" ".join(words[1:]), depth + 1)
          continue
      if prog == "xargs" and depth < 3:
          rest = [w for w in words[1:] if not w.startswith("-")]
          if rest:
              check(" ".join(rest), depth + 1)
          continue
      if prog == "gh":
          deny("Not needed here: `site status` says what waits to go live, whether %s has looked at a request, what "
               "he wrote, and whether he approved it. Use that." % cfg["approver"])
      if prog == "git":
          check_git(words)
      elif prog == "rm":
          targets = [w for w in words[1:] if not w.startswith("-")]
          if any(w.startswith("-") and re.search(r"[rR]", w) for w in words[1:]) and not all(
                  re.search(r"(_tmp|/tmp/|TMPDIR|\.cache|Downloads)", t) for t in targets):
              deny("Deleting whole folders is blocked in the website copy. To throw away edits use "
                   "site undo-unsaved or site undo-file <file>.")
          root = site_root(cwd)
          if root:
              for t in targets:
                  try:
                      rel = os.path.relpath(os.path.join(cwd, t), root).replace(os.sep, "/")
                  except ValueError:          # a path on another drive: not the website
                      continue
                  if not rel.startswith("..") and is_protected(rel):
                      deny(why_protected(rel, cfg["approver"]))

check(cmd)
sys.exit(0)
