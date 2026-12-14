---
name: layout-and-design
description: Any change to how the website looks - move, add or remove sections and photos, new section layouts, colours, fonts, sizes, spacing, "make it pop", a redesign of a page, or a change to the look of every page (buttons, headings, the menu's look). Use for any request about how a page looks rather than what it says.
---

# Layout and design

The person has full design freedom. Automatic checks stop anything that would break how the site
works; taste is theirs. Never refuse a design wish because it is "new styling".

**Where the change goes**
- **One page** (most requests): the page's own `<style>` block in `<head>` and its own classes. Give
  the section(s) a class of their own (`class="... saunas-hero"`) and write rules for that class
  (`.saunas-hero h2 { ... }`). Rules for bare tags (`h2 { }`, `a { }`) or for the menu, footer or form
  classes restyle those on this page too - the checks point it out; fine only if that's what they want.
- **Every page** ("make all the buttons gold", "bigger headings everywhere"): the sitewide stylesheets.
  Every page loads three: `css/style.css`, `new-website/assets/css/style.css` (the newer design: most
  buttons such as `.btn-outline` / `.btn-submit`, headings and sections live here) and `nav/nav.css`
  (the menu, including its phone button). Find where the thing is styled first (Grep for its class in
  those three) and change it there; something that looks the same in the menu may be styled separately
  in `nav/nav.css`. Edit the readable `.css` file, never a
  `.min.css` one - the tools copy it across so the preview shows it. Say first, plainly: "This changes
  every page that has these buttons" and, after the edit, show two of the pages `site check` names.
  For a before/after, show the same page on the live site and in the preview side by side.
- New layouts are fine: copy a section pattern from another page, or build a new one with Bootstrap
  classes (`row`, `col-md-6`...) plus the page's own class. Keep alternating section backgrounds
  (black #000 / dark teal #1E3636) in order unless they want otherwise.
- New fonts: Google Fonts `<link>` in the page's `<head>` is fine.
- Never change the menu inside a page (it's in `nav/nav.html`, see the new-page skill), and never
  remove tracking tags. The footer, contact forms and scripts (anything that moves or reacts: sliders,
  galleries, FAQs) may be changed: edit the readable source (`js/x.js`, never `js/x.min.js`), keep the
  `id`s and classes a script or form looks for, then click through that part in the preview yourself.
  `site check` lists script errors the preview saw and anything that would stop a form sending.

**Vague wishes** ("make it pop", "more modern"): ask ONE thing (which page, if unclear), look at the
page yourself and suggest 2-3 concrete options (A, B, C) by what they'll see: "A) a big full-width
photo at the top with the heading over it, B) the three services as cards with icons, C) gold
headings and more space between sections."

**Always**
0. Make every change with the Edit tool (many small Edits are fine) - never a python/sed script or
   shell command: those pop up an "Allow?" box for the person and skip the checks.
1. Describe the plan in plain words and wait for a yes ("I'll put the FAQ above the photos and make
   the section headings gold; the sections below swap background colour so they still alternate").
2. Edit, then look at it in the preview yourself; offer to show the phone version (switch the preview
   to phone size and back). If they didn't look phone-sized, the note says "not checked on a phone yet".
3. If a check message appears after an edit, fix it before going on (tell the person only "tidying
   up one thing").
4. `site check`, then save it (`site save "..."`, the show skill). Don't ask about going live after every change: when the person seems done for now (or asks), offer ONCE to send what of theirs is waiting (the go-live skill).
