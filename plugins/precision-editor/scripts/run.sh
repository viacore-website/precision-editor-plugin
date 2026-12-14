#!/bin/sh
# Runs one of this plugin's Python hook scripts.
# On a Mac, python3 is only touched once the Command Line Tools are installed: before
# that, running python3 pops up the "install developer tools" window, which would
# confuse someone who has not started setup yet.
script="$1"
dir=$(cd "$(dirname "$0")" && pwd)

if [ "$(uname)" = "Darwin" ] && ! xcode-select -p >/dev/null 2>&1; then
  if [ "$script" = "session_start.py" ]; then
    cat "$dir/context_no_tools.txt"
  fi
  exit 0
fi

. "$dir/find_python.sh"
if [ -n "$PY" ]; then
  exec "$PY" $PYFLAG "$dir/$script"
fi

if [ "$script" = "session_start.py" ]; then
  cat "$dir/context_no_tools.txt"
fi
exit 0
