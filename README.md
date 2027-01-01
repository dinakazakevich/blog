# Dina's blog

The source of <https://dinakazakevich.github.io/blog/>, built with Jekyll and the Minima theme. Every push to `main` is built, checked and published. If a check fails, the previous version stays online and GitHub emails you.

This repository is public, so anyone can read every file in it, including `%%comments%%` in notes.

## Publish from Obsidian

Set up once:

1. Install the **Enveloppe** community plugin.
2. Create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) for the `blog` repository only, with read and write access to **Contents** and **Pull requests**.
3. In Enveloppe, set the repository to `dinakazakevich/blog`, the branch to `main`, the default upload folder to `Posts` and the attachment folder to `Attachments`. Leave link conversion off, because this site converts Obsidian links itself.

For each post, add these properties and run **Enveloppe: Upload single current active note**:

```yaml
share: true
date: 2027-01-31
```

| In Obsidian | On the blog |
| --- | --- |
| File name | Title and address. Add `title` or `slug` to change either |
| `[[Note]]`, `[[Note#Heading\|text]]` | Link to that post, or plain text if the note is not published |
| `![[image.png]]`, `![[image.png\|300]]` | Image, with the width if given |
| `> [!tip] Title` | Quote with a bold title |
| `==text==` | Highlight |
| `%%text%%` | Left out of the page |

Renaming a note changes its address, so set `slug` before renaming a published one. Embedding one note in another (`![[Note]]`) gives a link, not the note's text.

## Run it locally

```bash
bundle install
bundle exec jekyll serve   # http://localhost:4000/blog/
```
