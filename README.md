# Dina's blog

The source of <https://dinakazakevich.github.io/blog/>, built with Jekyll and the Minima theme. Every push to `main` is built, checked and published. If a check fails, the previous version stays online and GitHub emails you.

This repository is public, so anyone can read every file in it, including `%%comments%%` in notes and older versions of a note.

## Publish from Obsidian

Notes live in the `published` folder of the vault, whose backup goes to a private GitHub repository. After each backup, a workflow there copies that one folder to `published/` here, and the blog rebuilds.

- **Publish:** move the note into `published`. It goes live with the next backup. Images it shows are taken from the vault's `assets` folder, where Obsidian puts pasted ones.
- **Edit:** change the note in the vault. Changes made in this repository are overwritten.
- **Unpublish:** move the note out of `published`.

Every backup publishes, so make big edits to a live post in a copy outside `published`.

Set up once, in the private vault repository:

1. Create a key pair with `ssh-keygen -t ed25519 -f blog_key -N ""`.
2. Add `blog_key.pub` to this repository under Settings > Deploy keys, with write access.
3. Add the contents of `blog_key` to the vault repository under Settings > Secrets and variables > Actions, as `BLOG_DEPLOY_KEY`. Then delete both files.
4. Add the workflow to the vault repository as `.github/workflows/publish.yml`.

| In Obsidian | On the blog |
| --- | --- |
| File name | Title and address. Add a `title` or `slug` property to change either |
| `date` property (optional) | Publication date. Without it, the day the note first reached this repository |
| `description` property (optional) | Summary under the title on the home page and in search results. Without it, the start of the first paragraph |
| `[[Note]]`, `[[Note#Heading\|text]]` | Link to that post, or plain text if the note is not published |
| `![[image.png]]`, `![[image.png\|300]]` | Image. With a width, it opens at full size when clicked |
| `> [!tip] Title` | Quote with a bold title |
| `==text==` | Highlight |
| `%%text%%` | Left out of the page |

Good to know:

- If an image is in neither `assets` nor `published`, the build stops and names it. The blog stays as it was.
- Renaming a note changes its address, so set `slug` before renaming a published one.
- Embedding one note in another (`![[Note]]`) gives a link, not the note's text.

**Without the workflow:** clone this repository into a folder of the vault, add that folder to the vault's `.gitignore`, and push it with GitHub Desktop. Posts are then stored only here, not in the vault's backup.

## Change the favicon

Replace `favicon.png` with another square PNG, 128 pixels or larger. Then raise the number after `?v=` in `_includes/head.html`, so browsers drop the old icon. Publishing from Obsidian never touches it.

## Run it locally

```bash
bundle install
bundle exec jekyll serve   # http://localhost:4000/blog/
```
