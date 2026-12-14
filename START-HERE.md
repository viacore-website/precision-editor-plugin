# Setting up the Precision website editor (instructions for Claude)

The person who asked you to read this is NOT technical. They pasted one message and expect you to do
the rest with them. Talk in plain words, one short step at a time, and tell them what is about to
happen before it happens. Never ask for a password in the chat.

Before anything else, tell them (3 sentences, no more): this takes about half an hour in 6 short parts;
you do the typing; they will click a few **Install** / **Yes** buttons, sign in to GitHub once in the
browser, and answer two questions. Also say: "About 20 little boxes will ask you to **Allow** what I'm
doing today - that's me, click Allow. After today there are almost none, and nothing here can change the
live website." Start each part with "Part X of 6: <plain name>".

First find out which computer this is: run `uname -s`. `Darwin` = a Mac. Anything with `MINGW`, `MSYS`
or `CYGWIN` = Windows. Follow only that computer's steps below.

Before Part 1, check they have what only they or Kyle can sort out, and stop politely if not:
- A GitHub account, and Kyle's invitation email for the website accepted.
  No account: they sign up at https://github.com/signup and send Kyle their username; stop there.
- Mac: macOS 14 or newer (`sw_vers -productVersion`) and an account that can install programs
  (`id -Gn | grep -qw admin`). Otherwise: "please tell Kyle" and stop.

## Part 1 of 6: tools Claude needs

**Mac:** Apple's developer tools (they include git). If `xcode-select -p` fails, run
`xcode-select --install`: a window appears; they click **Install** (not "Get Xcode"), then **Agree**
(5-15 minutes). Wait for it in the background:
`until xcode-select -p >/dev/null 2>&1; do sleep 15; done; git --version` (`run_in_background`).

**Windows:** git is already there (this app needs it). Python: if neither `py -3 --version` nor
`python --version` works (a "Microsoft Store" message counts as not working), install it:
```sh
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
```

## Part 2 of 6: the editing tool

1. Download it (it's public, no sign-in needed):
   ```sh
   git clone --quiet https://github.com/viacore-website/precision-editor-plugin.git ~/precision-editor-plugin
   ```
   (If `~/precision-editor-plugin` already exists: `git -C ~/precision-editor-plugin pull --ff-only` instead.)
2. Install it into Claude. The `claude` command-line tool shares this app's settings. If
   `claude --version` doesn't work, install it with the official installer, then call it by its full path
   (this session doesn't see the new PATH):
   - Mac: `curl -fsSL https://claude.ai/install.sh | bash` -> `~/.local/bin/claude`
   - Windows (PowerShell tool): `irm https://claude.ai/install.ps1 | iex` -> `~/.local/bin/claude.exe`
   ```sh
   claude plugin marketplace add ~/precision-editor-plugin
   claude plugin install precision-editor@precision-landscaping-editor
   claude plugin list
   ```
   `claude plugin list` must show `precision-editor` enabled. If it doesn't after two tries, ask them to
   send Kyle a screenshot of this conversation, and stop.

## Parts 3-6: the one-time setup, in THIS session

Carry straight on (don't ask them to open a new session): read
`~/precision-editor-plugin/plugins/precision-editor/skills/setup/SKILL.md` and follow it from part 2
(part 1 there is what you just did), for this computer, with these differences for this first session:
- The `site` command isn't on the PATH yet: call it by its full path,
  `~/precision-editor-plugin/plugins/precision-editor/bin/site`.
- `${CLAUDE_PLUGIN_ROOT}` in that file means `~/precision-editor-plugin/plugins/precision-editor`.
- Its part 6 (automatic updates) is already done: the folder you downloaded updates itself.

At the end, the setup skill tells them how to open their website; that is when the editor (with its
live preview and the editor bar) starts working.
