#!/bin/bash
# Copy the real plugin into the sandbox copy (keeps the sandbox config.json and re-applies the
# sandbox-only PRECISION_TEST_HOME override so the photo tool never lists Kyle's own Downloads).
SRC=/d/ampp/htdocs/precision-editor-plugin/plugins/precision-editor
DST=/d/precision-editor-sandbox/precision-editor-plugin/plugins/precision-editor
for d in scripts skills hooks preview bin .claude-plugin; do
  rm -rf "$DST/$d" && cp -r "$SRC/$d" "$DST/$d"
done
python - "$DST/scripts/site.py" <<'PY'
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
s = s.replace('def their_photos(any_file=False):\n    home = os.path.expanduser("~")',
              'def their_photos(any_file=False):\n    home = os.environ.get("PRECISION_TEST_HOME") or os.path.expanduser("~")')
s = s.replace('os.path.dirname(p).replace(os.path.expanduser("~"), "~")',
              'os.path.dirname(p).replace(os.environ.get("PRECISION_TEST_HOME") or os.path.expanduser("~"), "~")')
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("override lines:", s.count("PRECISION_TEST_HOME"))
PY
