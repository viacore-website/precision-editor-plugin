---
name: edit-text
description: Change words on the Precision Landscaping website - headings, paragraphs, prices, FAQs, page titles and Google descriptions, text inside blog posts, typos. Use when the person wants to reword, fix a typo, update a price or change any text.
---

# Change text

1. **A change must be open** (`site status`); if not, follow the start skill.

2. **Find every place the text lives.**
   - Pages are the `.html` files (city pages sit in folders such as `deck-installation/`).
     Search with `site find "<words>"`: it lists every page and blog post (by title) that has them, and
     which part (page text, Google title, hidden details for Google, menu/footer). Never awk/sed/find.
     `site find "<words>" --page <page>` looks in one page only (handy for "About us").
     If it prints a HEADS-UP (a colleague has saved changes on that page that aren't live yet), say so in
     one calm sentence inside your proposal - no extra question. Only if theirs already does the same
     thing, suggest leaving it.
   - **Blog posts are not separate files**: every post is an entry in `php/blogdata.php` (the
     `pools/` subsite has its own `pools/php/blogdata.php`). A post's text is in its `content`; its
     Google title is `metaTitle`, its Google description and card text is `summary`, its page heading
     is `h1`. When changing a fact in a post, check all of these, and every occurrence inside
     `content` (Grep within the entry), not only the first.
   - **Prices, phone numbers, hours and other facts** usually appear in several places: other pages,
     city pages, blog posts, FAQ answers and the structured data (`<script type="application/ld+json">`).
     Search the whole site (`site find`). Tell the person in ONE line how many other places have it and
     name up to 5 ("13 other pages say 15 years, like Hardscape and Interlocking - change those too?");
     quote them only if asked. Change what they agree belongs to this request and mention the rest in the
     note to Kyle instead of silently leaving it.
   - If the text cannot be found, say so honestly; do not guess.
   - **"The heading" is often ambiguous.** Most pages have TWO big headings: the banner title written
     on the top photo (often a `<span class="banner-...">`, a hero `<h1>`/`<h2>` or similar inside the
     banner section), and the main heading below the photo (`<h1>`). When the person says "the
     heading", "the big heading", "the title" or "the words on the photo" and both exist, quote both
     in your proposal and let their pick be the yes ("A: the words on the photo -> ..., or B: the heading
     below it -> ...? I'd change B."), or suggest clicking it with Select in the preview. Never assume.

3. **Show before you change - always.** Show the current text and your proposed new text and wait for
   a yes. Short text: quote it (Now: ... / New: ...). Long text (more than about 50 words): don't paste
   it all - name it ("the 3 paragraphs under Interlocking Services Toronto, starting 'Transform your
   outdoor spaces...'") and show the new version in full. When they can't say exactly what they want
   (shorter, friendlier, better), offer 2-3 short labelled versions (A, B, C) straight away and ask which.
   Flag anything you added that wasn't in their words or the old text (a claim, a number). Change only what was asked: keep the person's wording exactly (case,
   punctuation), and do not "improve" nearby copy, headings or dash styles unprompted. For a typo hunt
   on a page, list the typos you found and let them pick.

4. **Edit only the words, one place at a time** with the Edit tool (never sed/perl/python scripts across
   many files: they can damage pages and skip the checks). Keep every tag, class, link and attribute exactly as it is. Keep special
   characters exactly (stars, check marks, accents, curly quotes, `&amp;`, `&nbsp;`); never retype a
   whole line to change one word. In `php/blogdata.php` every `"` inside text must be written `\"`.
   For a page's Google title or description, keep `<title>`, `<meta name="description">` and the
   matching `og:`/`twitter:` lines in step.

5. **Menu wording** is changed in `nav/nav.html`, then `site menu` puts it on every page. **Footer and
   contact-form wording** is fine to change: every page carries its own copy of the footer, so ask whether
   they mean this page or every page (`site find` lists them). In a contact form change only the words
   (labels, placeholders, button text, messages) and keep every `id` and `name` as it is: the form's
   sending script looks for them (the checks catch it).

6. Sum up in one sentence what changed ("It's showing beside the chat" when the live preview is on).
   Save it straight away (`site save "..."`) without asking. End with ONE question: the next thing they
   might want ("Anything else on this page?"). Don't ask about going live after every change: when they
   seem done for now (or ask), offer ONCE to send what of theirs is waiting (the go-live skill).
