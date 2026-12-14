---
name: setup
description: One-time setup of this computer for editing the Precision Landscaping website - Apple developer tools, GitHub sign-in, downloading the website, the photo tool, the live preview. Use when the person is new, when the session context says the computer is not set up or the website is not downloaded, or when they ask to get set up.
---

# Set up this computer (one time, about half an hour)

The person is not technical. Unless START-HERE.md already did, tell them first, honestly, in three
sentences: about half an hour in short numbered parts; you do the typing; they will click **Install**
twice, type their Mac password once, sign in to GitHub once in the browser, and answer two questions.
Also: "About 20 little boxes will ask you to **Allow** what I'm doing during setup - that's me, click
Allow. After today there are almost none." Start each part with "Part X of 6: <plain name>":
START-HERE's install is Part 1; this file's parts 1 = "Part 2 of 6: Apple's tools", 2+3 = "Part 3 of 6:
GitHub sign-in", 4 = "Part 4 of 6: Downloading the website", 5+6 = "Part 5 of 6: Photo tool and
preview", 7 = "Part 6 of 6: Opening your website". (Without START-HERE, the same names apply.) Do ONE part at a time and wait whenever they have to click something. While
something downloads, use the wait to tell them how editing will feel (their website beside the chat,
Select to point at things, Go live). Never ask them to type a password into the chat: Mac
passwords go into the Mac's own window, GitHub passwords into GitHub's page in the browser.

Settings come from `config.json` in the plugin folder (`${CLAUDE_PLUGIN_ROOT}`).

**Mac or Windows?** `uname -s`: `Darwin` = Mac; `MINGW`/`MSYS`/`CYGWIN` = Windows. Each part below says
where Windows differs ("**Windows:**"); everything else is the same on both. On Windows, `~` is their user
folder (C:\Users\<name>), and Windows' own "Do you want to allow this app to make changes?" box is the
equivalent of the Mac password window: they click **Yes**.

## 0. See what is already done (without triggering pop-ups)

```sh
uname -s; uname -m; sw_vers -productVersion
xcode-select -p
```
Only if `xcode-select -p` succeeded, also run:
```sh
git --version; git config --global credential.helper
git -C ~/precision-website rev-parse --verify HEAD && ls ~/precision-website/index.html
```
Skip every part that is already done. (Running git before part 1 would pop up Apple's installer
window unexplained.)

**Windows:** instead run `cmd //c ver; git --version; git config --global credential.helper; py -3 --version
|| python --version` and the same website check. git is already installed (this app needs it), and
Windows' git includes the GitHub sign-in helper (credential helper `manager`), so parts 1 and 2.2 shrink.

**Stop early, before part 1, if something is missing that only Kyle or the person can fix**, so they
never sit through a 15-minute install for nothing:
- macOS older than 14 (`sw_vers -productVersion` below 14): the GitHub sign-in helper needs macOS 14.
  Say so plainly and ask them to tell Kyle the version number.
- The Mac account can't install programs (`id -Gn | grep -qw admin` fails): Apple's tools and the GitHub
  helper need an administrator. Say: "Your Mac account isn't allowed to install programs (often the
  case when IT manages the Mac). Please tell Kyle; he'll sort it out." and stop.
- Ask: "Did you get an email from GitHub inviting you to the website, and click Accept?" If not, open
  the invitation page for them (`open <inviteUrl>`) and help them accept; if they have no GitHub account at all, they sign up
  at https://github.com/signup and send Kyle their username - stop there until Kyle has invited them.

## 1. Apple developer tools (Mac) / Python (Windows)

**Windows:** no Apple tools. If Python is missing (or only a "Microsoft Store" placeholder answers), run
`winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements
--accept-source-agreements`, then go straight to `site setup-permissions --auto-edits` below.

**Mac:**

Run `xcode-select --install`. Tell them: a window appears; click **Install** (not "Get Xcode"), then
**Agree**. It takes 5-15 minutes, and you will notice by yourself when it's done: run
`until xcode-select -p >/dev/null 2>&1; do sleep 15; done; git --version` in the background
(`run_in_background`, up to 25 minutes) and carry on when it finishes. They don't need to tell you.

Then pre-approve the editing steps right away, so the rest of setup and every later session asks
fewer questions (python works now):
```sh
site setup-permissions --auto-edits
```
(Say it in plain words: "I've set your Claude so the everyday editing steps don't ask you each time.
I still show you every change and wait for your yes before making it, and nothing goes live without
Kyle." If they'd rather click Allow for every edit too, run `site setup-permissions` without
`--auto-edits` instead.)

## 2. GitHub (where the website's files live)

1. They need a GitHub account and must accept Kyle's invitation to the website (an email from
   GitHub; `inviteUrl` in config). The editing tool itself is public. No account: they sign
   up at https://github.com/signup and send Kyle their username; stop until Kyle has invited them.
   GitHub asks new accounts to turn on two-step sign-in: the iPhone's Passwords app or a passkey is
   the easiest way.
2. **Windows: skip this step** (the helper comes with Windows' git).
   Mac: Install the GitHub sign-in helper (Git Credential Manager, needs macOS 14 or newer; for an older
   Mac stop and tell them to ask Kyle). Download the installer for their chip (`uname -m`: arm64 =
   Apple chip) from config `gcm` and open it:
   ```sh
   curl -fsSL "<gcm url for this chip>" -o ~/Downloads/github-sign-in-helper.pkg && open ~/Downloads/github-sign-in-helper.pkg
   ```
   They click through the installer (it may ask for their Mac password in a Mac window). Check with
   `git credential-manager --version`.
3. Sign in once (Bash timeout 300000):
   ```sh
   git credential-manager github login --browser
   ```
   The browser opens GitHub; they sign in and click **Authorize**, then come back. Check with
   `git credential-manager github list`.
4. Check the invitation really works before the big download (no Allow box worth worrying about):
   ```sh
   GIT_TERMINAL_PROMPT=0 git ls-remote <cloneUrl> HEAD
   GIT_TERMINAL_PROMPT=0 git ls-remote <pluginRepoUrl> HEAD
   ```
   "Repository not found", "not found", "denied" or 403 all mean that invitation is not accepted yet
   (or went to another GitHub account): `open <inviteUrl>` (or `<pluginInviteUrl>`; on Windows
   `cmd //c start "" "<url>"`) so GitHub's Accept page opens, they click **Accept**, then try again.

(The installer window is titled "Git Credential Manager": that is the GitHub sign-in helper.)

If any of this fails twice, stop and tell them to send Kyle a screenshot; no workarounds.

## 3. Their name on saved work

Ask for their full name and the email they use with GitHub:
```sh
git config --global user.name "Their Name"
git config --global user.email "their@email"
```

## 4. Download the website (several minutes)

Tell them it downloads the whole website (about 700 MB). Run it in the background
(`run_in_background`), then check it finished:
```sh
git clone --progress --filter=blob:none --branch showdomain <cloneUrl> ~/precision-website
git -C ~/precision-website rev-parse --verify HEAD && ls ~/precision-website/index.html
```
"Repository not found", "not found", "denied" or 403 mean the website invitation is not accepted yet:
see part 2.4.

## 5. Photo tool, pre-approved steps, live preview

```sh
python3 -m venv ~/.precision-editor/venv
~/.precision-editor/venv/bin/pip install --quiet --only-binary=:all: pillow==11.3.0 pillow-heif==1.1.1
~/.precision-editor/venv/bin/python -c "import PIL, pillow_heif; print('photo tool ok')"
```
**Windows:** the same with `py -3 -m venv ~/.precision-editor/venv` (or `python -m venv ...` if `py` is
missing), and `~/.precision-editor/venv/Scripts/pip` / `~/.precision-editor/venv/Scripts/python` instead of
`venv/bin/...`. If `site setup-preview` says the Visual C++ runtime is missing, run the winget command it
prints (Windows asks to allow changes: they click **Yes**), then `site setup-preview` again.
(Ignore pip's suggestion to upgrade itself.) If part 1 was skipped because the tools were already
there, run `site setup-permissions --auto-edits` now (see part 1). Then, from inside the website
folder, install the live preview (downloads a small program):
```sh
cd ~/precision-website && site setup-preview
```

## 6. Automatic updates for this tool

The tool's folder is two levels above `${CLAUDE_PLUGIN_ROOT}`. If it is not already a copy of Kyle's
private repository (`git -C <that folder> remote get-url origin` fails), make it one:
```sh
M="<that folder>"
git clone --quiet <pluginRepoUrl> "$M.new" && mv "$M" "$M.old" && mv "$M.new" "$M" && rm -r "$M.old"
```
If the clone is refused, skip this (editing works without it) and tell them to accept the second
invitation or ask Kyle.

## 7. Finish: open the website folder

If you have a tool that starts a new session in a folder, start one in `~/precision-website` with the
first message "Hi, please open my website", and tell them to click it in the list. Otherwise give the exact
clicks, one per line, and wait while they do it:
- Click **New session** (top left).
- Click the folder name under the message box, choose **Open folder...**, press **Cmd+Shift+H** (jumps
  to the home folder), double-click **precision-website**, then **Open**.
  (Windows: in the folder window, click the address bar, type `%USERPROFILE%` and press Enter, click
  **precision-website** once, then **Select Folder**.)
- If you see a switch called **Worktree**, leave it off; it isn't needed.
- The first time, the app asks whether to trust the folder: click **Trust**.
- Type **hi** and press Return (Enter on Windows). Your website opens beside the chat and Claude says hello. If nothing opens
  within a minute, or Claude doesn't mention the website, send Kyle a screenshot.

Then tell them how every day starts, in three short lines: open the Claude app, Code tab, pick the
**precision-website** session or folder and type hi; their website opens beside the chat; they say what
they'd like to change (for example *"the price on the decks page is wrong"*) or click **Select** on the
website. Nothing they do changes the live website: Kyle approves everything.
