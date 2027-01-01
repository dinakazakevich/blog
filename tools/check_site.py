#!/usr/bin/env python3
"""Fail if a built page links to a missing local page or image, or a migrated post is gone."""
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

root = Path(sys.argv[1])
repo = Path(__file__).resolve().parent.parent
config = (repo / "_config.yml").read_text()
host, base = (re.search(rf"(?m)^{key}:\s*([^\s#]+)", config).group(1).rstrip("/") for key in ("url", "baseurl"))
problems = []
warnings = []


def exists(path):
    target = root / unquote(path).lstrip("/")
    return target.is_file() or (target / "index.html").is_file()


class Links(HTMLParser):
    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name not in ("href", "src") or not value:
                continue
            url = urlparse(value)
            if url.netloc and f"{url.scheme}://{url.netloc}" != host:
                continue
            if url.scheme in ("", "http", "https") and url.fragment:
                target = root / unquote(url.path[len(base):]).lstrip("/") / "index.html" if url.path else file
                if target.is_file() and f'id="{unquote(url.fragment)}"' not in target.read_text():
                    warnings.append(f"WARNING {page}: {value} points to a heading that does not exist")
            if url.scheme not in ("", "http", "https") or not url.path:
                continue
            if not (url.path + "/").startswith(base + "/"):
                problems.append(f"{page}: {value} is outside {base}")
            elif not exists(url.path[len(base):]):
                problems.append(f"{page}: {value} does not exist")


pages = sorted(root.rglob("*.html"))
for file in pages:
    page = file.relative_to(root)
    Links().feed(file.read_text())

redirects = repo / "tools" / "redirects.csv"
if redirects.exists():
    for row in csv.DictReader(redirects.open()):
        if not exists(urlparse(row["new_url"]).path[len(base):]):
            problems.append(f"migrated post missing: {row['new_url']}")
if not (root / "feed.xml").is_file():
    problems.append("feed.xml is missing")
elif any((repo / "published").rglob("*.md")) and "<entry" not in (root / "feed.xml").read_text():
    problems.append("feed.xml has no posts")

print("\n".join(warnings + problems) if problems or warnings else f"{len(pages)} pages OK")
sys.exit(bool(problems))
