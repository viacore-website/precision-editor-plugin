# Sets PY to a working Python 3.6+ program (or empty) and PYFLAG to its extra flag ("-3" for py). Sourced by run.sh and bin/site.
# Windows: skips the Microsoft Store placeholder (WindowsApps\python3.exe opens the Store), then
# tries the py launcher and a per-user install from winget (not on PATH until a new session).
PY=""
PYFLAG=""
ok() { "$@" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)' >/dev/null 2>&1; }
for cand in python3 python; do
  p=$(command -v "$cand" 2>/dev/null) || continue
  case "$p" in *WindowsApps*) continue ;; esac
  if ok "$cand"; then PY="$cand"; break; fi
done
if [ -z "$PY" ] && command -v py >/dev/null 2>&1 && ok py -3; then PY="py"; PYFLAG="-3"; fi
if [ -z "$PY" ] && [ -n "$LOCALAPPDATA" ]; then
  for p in "$(cygpath -u "$LOCALAPPDATA" 2>/dev/null || echo "$LOCALAPPDATA")"/Programs/Python/Python3*/python.exe; do
    if [ -x "$p" ] && ok "$p"; then PY="$p"; break; fi
  done
fi
