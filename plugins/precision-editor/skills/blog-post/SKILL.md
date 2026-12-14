---
name: blog-post
description: Add a new blog post to the Precision Landscaping website from a Google Doc (or pasted text), with its photos; or hide/unlist a post. Use when the person wants to add, publish, post, hide or take down a blog article.
---

# Add a blog post

The full house rules are in the website folder: `dev-files/HOW-TO-ADD-BLOG-POST.md`. Read it first
and follow it, with these differences for this setup:

- **Do not commit, push or lint yourself** (the guide's last section is for the developer): saving is `site save`
  (the show skill), going live is the go-live skill.
- **Photos:** use `site photo make <source> img/blog-media/<slug>-<topic>.webp --width 1200`, not
  sharp/node. Look at the NEWEST post (top of `php/blogdata.php`) and copy its image pattern exactly: if
  it uses `srcset` with `-800`/`-1200`/`-1600` files, make all three widths for every photo, and the
  banner's phone version if it has one.
- **Check:** escape every `"` inside the article as `\"` and copy the newest post's structure
  closely. Then run `site check` (it checks the blog file and that the new post shows) and fix any
  PROBLEM before going on; never run php yourself. The live preview page also says "This page has a
  typing mistake" when it breaks.
- **Sitemap:** add a `<url>` for `https://precisionlandscaping.ca/blog/<slug>` to `sitemap.xml`, in the
  same format and place as the newest post's entry, with today's date.

## Steps

1. **A change must be open** for this post (`site status`); if not, follow the start skill and name
   the change after the post. One post per change.

2. **Get the post.** Ask only: "Paste the post right here, title and all." Don't mention downloads or
   file types. Only if what they pasted lost its links or photos, suggest downloading it from Google Docs (File > Download > the option ending in
   ".md") and dragging that into the chat; never say "Markdown". For a downloaded file, ask its name and
   copy it in with `site photo import "<name>"` (works for any file in Downloads/Desktop), then Read the
   copy (never look in Downloads yourself). Photos are usually Dropbox links (`dl=0` -> `dl=1`); pictures pasted
   into the doc itself are screenshots, so ask for the original photo files.

3. **Confirm the basics** before writing, under about 120 words: ask only what needs their decision
   (at most 3: usually the title and the banner photo, plus any warning - a photo that doesn't match,
   a link to a page that doesn't exist, a price stated as fact, editor notes like `NOTE:` /
   `POSSIBLE CHANGE` / text after `END OF BLOG` that will NOT be published). Put the rest in one line:
   "I'll also handle the web address, the Google title and description and today's date." One yes
   covers it all.

4. **Write the post** as the guide says: the new entry at the top of `$posts` in `php/blogdata.php`,
   images in `img/blog-media/`, links checked (every `../page.html` must exist, every linked post slug
   must exist in `blogdata.php`). Keep the writer's wording, headings and capitalisation exactly as in
   the doc; do not add headings or reword.

   If the doc or the person says it must wait (not be published yet), add `"draft" => true,` as the
   entry's first field (see the guide) and say so in the note to Kyle.

5. Tell them in one or two sentences what was added (title, number of photos; it's showing in the
   preview at /blog/<slug>), then save it (`site save "..."`, the show skill). Don't ask about going live after every change: when the person seems done for now (or asks), offer ONCE to send what of theirs is waiting (the go-live skill).
   On the preview site the post is at `<preview site address>/blog/<slug>`.

## Hide a post (keep its link working)

Use the guide's `"unlisted" => true` option (the post's address still works, with noindex, but it is
left out of every list and the sitemap). Check other posts that link to it and mention them. Deleting
a post breaks its address for anyone who has it: suggest unlisting instead, and if they still want it
deleted, delete its entry and add a redirect for its address in `.htaccess` (copy an existing
`Redirect 301` line; the checks look at it), and say so in the go-live note.
