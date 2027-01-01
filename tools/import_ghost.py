#!/usr/bin/env python3
"""Turn the published posts of a Ghost export into notes in published/.

    python3 tools/import_ghost.py report  export.json --site https://example.com
    python3 tools/import_ghost.py import  export.json --site https://example.com [--images FOLDER]
    bundle exec jekyll build
    python3 tools/import_ghost.py verify  export.json --site https://example.com [--images FOLDER]

Cover images are always dropped. Images inside posts are dropped too, unless --images
names a copy of Ghost's content/images folder. Keep the export itself out of this
repository: it can hold drafts and email addresses.
"""
import argparse
import csv
import json
import re
import shutil
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

ROOT = Path(__file__).resolve().parent.parent
RESERVED = {"about", "projects", "tag", "assets", "published", "404"}
KNOWN_CARDS = {"image", "gallery", "embed", "bookmark", "code", "html", "markdown", "hr", "button"}


def config(key):
    match = re.search(rf"(?m)^{key}:\s*([^\s#]+)", (ROOT / "_config.yml").read_text())
    return match.group(1).rstrip("/") if match else ""


def read_export(path, site):
    """Return the published posts, and say what was left out."""
    data = json.loads(Path(path).read_text())["db"][0]["data"]
    tags = {t["id"]: t["name"] for t in data.get("tags", []) if t.get("visibility", "public") == "public"}
    links = sorted(data.get("posts_tags", []), key=lambda link: link.get("sort_order", 0))
    posts = []
    for post in data["posts"]:
        kind = "page" if post.get("type", "post") == "page" or post.get("page") else post["status"]
        if kind != "published":
            print(f"LEFT OUT ({kind}): {post['title']}")
            continue
        if post.get("visibility", "public") != "public":
            print(f"CHECK: '{post['title']}' was for {post['visibility']} only and would become public")
        if not post.get("html"):
            print(f"CHECK: '{post['title']}' has no text in the export")
        posts.append({
            "slug": post["slug"],
            "title": post["title"],
            "date": post["published_at"],
            "description": post.get("custom_excerpt") or "",
            "tags": [tags[l["tag_id"]] for l in links if l["post_id"] == post["id"] and l["tag_id"] in tags],
            "html": (post.get("html") or "").replace("__GHOST_URL__", site),
        })
    return posts


def prepare(post, images, drop=()):
    """Parse a post and remove what is dropped on purpose."""
    soup = BeautifulSoup(post["html"], "html.parser")
    for card in soup.select(".kg-bookmark-card"):
        link, title = card.select_one("a[href]"), card.select_one(".kg-bookmark-title")
        new = soup.new_tag("a", href=link["href"])
        new.string = title.get_text(strip=True) if title else link["href"]
        paragraph = soup.new_tag("p")
        paragraph.append(new)
        card.replace_with(paragraph)
    for script in soup.find_all(["script", "style"]):
        script.decompose()
    # Ghost shows the custom excerpt above the post; Minima does not.
    intro = post["description"]
    if intro and intro[:40] not in soup.get_text():
        paragraph, emphasis = soup.new_tag("p"), soup.new_tag("em")
        emphasis.string = intro.strip()
        paragraph.append(emphasis)
        soup.insert(0, paragraph)
    for paragraph in soup.find_all("p"):
        if re.fullmatch(r"\s*Photo by .{1,60} (/|on) Unsplash\s*", paragraph.get_text()):
            paragraph.decompose()  # credit of a dropped cover
    for img in soup.find_all("img"):
        if images and img["src"].endswith(tuple(drop)):
            (img.find_parent("figure") or img).decompose()
    if not images:
        for img in soup.find_all("img"):
            figure = img.find_parent("figure")
            if not img.decomposed:
                (figure or img).decompose()
        for rule in soup.find_all("hr"):  # rules that only separated the images
            following = rule.find_next_sibling()
            if following is None or following.name == "hr":
                rule.decompose()
    return soup


class Converter(MarkdownConverter):
    def convert_iframe(self, el, text, parent_tags):
        return f"\n\n{el}\n\n"

    def convert_figcaption(self, el, text, parent_tags):
        return f"\n\n*{text.strip()}*\n\n" if text.strip() else ""

    def convert_p(self, el, text, parent_tags):
        # "2020. A year" or "- x" at the start of a paragraph is text, not a list.
        text = re.sub(r"^(\s*\d+)([.)]\s)", r"\1\\\2", text)
        text = re.sub(r"^(\s*)([-+>#]\s)", r"\1\\\2", text)
        return super().convert_p(el, text, parent_tags)

    def convert_figure(self, el, text, parent_tags):
        return f"\n\n{text.strip()}\n\n"

    def escape(self, text, parent_tags):
        text = super().escape(text, parent_tags)
        # Obsidian syntax and HTML tags that Ghost text did not mean.
        text = re.sub(r"<(?=[a-zA-Z/!?])", r"\\<", text)
        return re.sub(r"(==|%%|\[\[)", lambda m: "\\" + m[1][0] + "\\" + m[1][1], text)


def code_language(pre):
    code = pre.find("code")
    for name in (code.get("class") or []) if code else []:
        if name.startswith("language-"):
            return name.removeprefix("language-")
    return ""


def note_image(src, site):
    """Map an image address to its path inside Ghost's content/images folder."""
    url = urllib.parse.urlparse(urllib.parse.urljoin(site + "/", src))
    if url.netloc != urllib.parse.urlparse(site).netloc or "/content/images/" not in url.path:
        return None
    name = urllib.parse.unquote(url.path.split("/content/images/", 1)[1])
    name = re.sub(r"^size/w\d+(h\d+)?/", "", name)  # the full-size original
    if ".." in name.split("/"):
        sys.exit(f"Unexpected image path: {src}")
    return name


def convert(post, site, slugs, images, drop=()):
    soup = prepare(post, images, drop)
    for card in soup.select("[class*='-card']"):
        for name in card.get("class", []):
            kind = re.fullmatch(r"kg-(\w+)-card", name)
            if kind and kind.group(1) not in KNOWN_CARDS:
                print(f"CHECK: {post['slug']} has a '{kind.group(1)}' card; look at how it came out")
    for text in soup.find_all(string=re.compile(r"\n")):
        if not text.find_parent("pre"):
            text.replace_with(re.sub(r"\s*\n\s*", " ", text))
    for img in soup.find_all("img"):
        name = note_image(img["src"], site)
        if name is None:
            print(f"CHECK: {post['slug']} shows an image hosted elsewhere: {img['src']}")
            continue
        source, target = Path(images) / name, ROOT / "published" / "images" / name
        if not source.is_file():
            sys.exit(f"{post['slug']} needs {name}, which is not in {images}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if img.find_parent(class_="kg-gallery-card"):
            img.replace_with(f"GALLERY<{name}>")
        else:
            img["src"] = "images/" + urllib.parse.quote(name)
    for link in soup.find_all("a", href=True):
        link["href"] = link["href"].strip()
        url = urllib.parse.urljoin(site + "/", link["href"])
        if url != site and not url.startswith(site + "/"):
            continue
        parts = urllib.parse.urlparse(url)
        slug = parts.path.strip("/")
        if slug in slugs:
            link["href"] = f"{slug}.md" + (f"#{parts.fragment}" if parts.fragment else "")
        elif not slug:
            link["href"] = config("url") + config("baseurl") + "/"
        else:
            print(f"CHECK: {post['slug']} links to {url}, which is not being moved")
            link["href"] = url
    markdown = Converter(heading_style="ATX", bullets="-", newline_style="backslash",
                         code_language_callback=code_language).convert_soup(soup)
    # Galleries become small images side by side, which open at full size.
    markdown = re.sub(r"\s*GALLERY\\?<(.+?)>\s*", lambda m: f" ![[images/{m[1].replace(chr(92), '')}|230]] ", markdown)
    return re.sub(r"\n{3,}", "\n\n", markdown).strip() + "\n"


def run_report(args, posts):
    for post in posts:
        soup = BeautifulSoup(post["html"], "html.parser")
        images = [i for i in soup.find_all("img") if not i.find_parent(class_="kg-bookmark-card")]
        if images:
            print(f"{len(images)} images: {post['title']}")
            for img in images:
                print(f"    {img['src']}  {img.get('alt', '')}".rstrip())
    print(f"{len(posts)} published posts")


def run_import(args, posts):
    slugs = {p["slug"] for p in posts}
    if clash := slugs & RESERVED:
        sys.exit(f"These addresses clash with pages of this site: {sorted(clash)}")
    for post in posts:
        body = convert(post, args.site, slugs, args.images, args.drop)
        date = datetime.fromisoformat(post["date"].replace("Z", "+00:00")).astimezone(timezone.utc)
        front = {"title": post["title"], "date": f"{date:%Y-%m-%dT%H:%M:%S}", "description": post["description"],
                 "tags": [re.sub(r"\W+", "-", t.lower()).strip("-") for t in post["tags"]]}  # Obsidian tags have no spaces
        lines = [f"{key}: {value if key == 'date' else json.dumps(value, ensure_ascii=False)}" for key, value in front.items() if value]
        (ROOT / "published" / f"{post['slug']}.md").write_text("---\n" + "\n".join(lines) + "\n---\n\n" + body)

    new_base = config("url") + config("baseurl")
    with open(ROOT / "tools" / "redirects.csv", "w", newline="") as out:
        rows = csv.writer(out, lineterminator="\n")
        rows.writerow(["old_url", "new_url"])
        rows.writerows([f"{args.site}/{p['slug']}/", f"{new_base}/{p['slug']}/"] for p in posts)
    # Ghost accepts this file under Settings > Labs > Redirects.
    ghost = [{"from": f"^/{p['slug']}/?$", "to": f"{new_base}/{p['slug']}/", "permanent": True} for p in posts]
    ghost.append({"from": "^/rss/?$", "to": f"{new_base}/feed.xml", "permanent": True})
    (ROOT / "tools" / "ghost-redirects.json").write_text(json.dumps(ghost, indent=2) + "\n")
    print(f"{len(posts)} posts imported")


def run_verify(args, posts):
    problems = 0
    text = lambda node: "".join(re.findall(r"\w+", node.get_text()))
    for post in posts:
        page = ROOT / "_site" / post["slug"] / "index.html"
        if not page.exists():
            print(f"MISSING {post['slug']}")
            problems += 1
            continue
        old = prepare(post, args.images, args.drop)
        built = BeautifulSoup(page.read_text(), "html.parser")
        new = built.select_one(".post-content")
        checks = {"title": (post["title"].split(), built.select_one(".post-title").get_text().split()), "text": (text(old), text(new))}
        for name, selector in {"links": "a[href]:not(.full-size)", "rules": "hr", "embeds": "iframe", "images": "img", "headings": "h1,h2,h3,h4,h5,h6", "list items": "li"}.items():
            checks[name] = (len(old.select(selector)), len(new.select(selector)))
        for name, (a, b) in checks.items():
            if a != b:
                print(f"DIFFERENT {name}: {post['slug']}" + (f" (Ghost {a}, here {b})" if isinstance(a, int) else ""))
                problems += 1
    print(f"{len(posts)} posts compared, {problems} problems")
    sys.exit(bool(problems))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["report", "import", "verify"])
    parser.add_argument("export")
    parser.add_argument("--site", required=True, help="address of the Ghost blog")
    parser.add_argument("--images", help="copy of Ghost's content/images folder")
    parser.add_argument("--drop", action="append", default=[], metavar="NAME", help="leave out the image whose address ends in NAME")
    args = parser.parse_args()
    args.site = args.site.rstrip("/")
    {"report": run_report, "import": run_import, "verify": run_verify}[args.command](args, read_export(args.export, args.site))
