#!/usr/bin/env python3
"""Copy the published notes of an Obsidian vault into this blog.

    python3 tools/collect_notes.py VAULT BLOG

Replaces BLOG/published with VAULT/published, plus the images those notes embed from
VAULT/assets, which is where Obsidian puts pasted images. Nothing else is copied.
"""
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".bmp"}
EMBED = re.compile(r"!\[\[([^\]|#\\]+)|!\[[^\]]*\]\(<?([^)>]+)")


def files(folder):
    """Regular files only: a symbolic link could point at a private note."""
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        linked = any((folder / part).is_symlink() for part in [relative, *relative.parents])
        if path.is_file() and not linked and not any(p.startswith(".") for p in relative.parts):
            yield relative


def key(name):
    return unicodedata.normalize("NFC", Path(unquote(name.strip())).name).lower()


vault, blog = Path(sys.argv[1]), Path(sys.argv[2])
source, target = vault / "published", blog / "published"
notes = [f for f in files(source) if f.suffix == ".md"] if source.is_dir() else []
if not notes:
    sys.exit("No notes in published/. Stopping, so that the blog is not emptied by mistake.")

shutil.rmtree(target, ignore_errors=True)
for file in files(source):
    (target / file).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / file, target / file)

present = {key(f.name) for f in files(target)}
embedded = {key(a or b) for n in notes for a, b in EMBED.findall((source / n).read_text("utf-8"))}
assets = vault / "assets"
for file in files(assets) if assets.is_dir() else []:
    if file.suffix.lower() in IMAGES and key(file.name) in embedded - present:
        (target / "assets").mkdir(exist_ok=True)
        shutil.copyfile(assets / file, target / "assets" / file.name)
        present.add(key(file.name))
        print(f"Added {file.name} from assets")
print(f"{len(notes)} notes copied")
