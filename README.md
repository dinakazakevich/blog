# Dina's blog

The source of <https://dinakazakevich.github.io/blog/>, built with Jekyll and the Minima theme. Every push to `main` is built, checked and published. If a check fails, the previous version stays online and GitHub emails you.

This repository is public, so anyone can read every file in it, including `%%comments%%` in notes and older versions of a note.

## Publish from Obsidian

This repository sits in a folder of the vault. A note in `published/` is on the blog; a note anywhere else in the vault is private.

Set up once:

1. Install the **Git** community plugin and sign in to GitHub on the computer.
2. Run **Git: Clone an existing remote repo** with `https://github.com/dinakazakevich/blog.git`, and give a new folder such as `Blog`. Restart Obsidian.
3. In the plugin's advanced settings, check that **Repository folder within the vault** is `Blog`, and leave automatic commits off.

To publish, move the note and its images into `Blog/published`, then run **Git: Commit-and-sync**. Do the same after editing a note. To unpublish, move the note out and sync again.

| In Obsidian | On the blog |
| --- | --- |
| File name | Title and address. Add a `title` or `slug` property to change either |
| `date` property (optional) | Publication date. Without it, the day the note was first synced |
| `[[Note]]`, `[[Note#Heading\|text]]` | Link to that post, or plain text if the note is not published |
| `![[image.png]]`, `![[image.png\|300]]` | Image, with the width if given |
| `> [!tip] Title` | Quote with a bold title |
| `==text==` | Highlight |
| `%%text%%` | Left out of the page |

Good to know:

- If an image was not moved along, the build stops and names it. The blog stays as it was.
- Renaming a note changes its address, so set `slug` before renaming a published one.
- Embedding one note in another (`![[Note]]`) gives a link, not the note's text.
- Notes dropped elsewhere in the `Blog` folder are not uploaded.

## Run it locally

```bash
bundle install
bundle exec jekyll serve   # http://localhost:4000/blog/
```
