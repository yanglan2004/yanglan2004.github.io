#!/usr/bin/env python
"""Build the personal academic homepage into docs/.

    python build.py            # build once
    python build.py --serve    # build, then serve at http://localhost:8000

Sources
    site.yaml      site-wide config: identity, links, nav, news, publications
    content/*.md   static pages   (index.md -> /, cv.md -> /cv.html, ...)
    posts/*.md     blog posts     (YYYY-MM-DD-slug.md -> /blog/slug/)
    templates/     jinja2 templates
    assets/        copied verbatim to docs/assets/
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import xml.sax.saxutils as sax
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs"

MD_EXTENSIONS = ["extra", "toc", "sane_lists", "smarty", "codehilite", "admonition"]
MD_CONFIG = {"codehilite": {"guess_lang": False, "css_class": "highlight"}}

FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
POST_NAME = re.compile(r"\A(\d{4})-(\d{2})-(\d{2})-(.+)\Z")


# --- helpers ---------------------------------------------------------------

def parse_md_file(path: Path) -> tuple[dict, str]:
    """Return (front matter dict, markdown body) for a .md file."""
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    match = FRONT_MATTER.match(text)
    if match:
        meta = yaml.safe_load(match.group(1)) or {}
        text = text[match.end():]
    return meta, text


def render_md(text: str) -> str:
    md = markdown.Markdown(extensions=MD_EXTENSIONS, extension_configs=MD_CONFIG)
    return md.convert(text)


def bold_stars(text: str) -> str:
    """`**name**` -> `<strong>name</strong>`, used for author lists."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", sax.escape(text))


def page_url(rel_path: str) -> str:
    """Site-root-relative URL for a generated file (index.html -> directory URL)."""
    url = "/" + rel_path
    return url[: -len("index.html")] if url.endswith("index.html") else url


def build_person_ld(site: dict, shown_links: list[dict]) -> str:
    """schema.org Person block, serialised here so Jinja never HTML-escapes the URLs."""
    base = (site.get("url") or "").rstrip("/")
    data = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": site.get("name"),
        "url": f"{base}/",
        "image": f"{base}{site.get('photo', '')}",
        "email": f"mailto:{site.get('email', '')}",
        "jobTitle": "PhD Student",
        "description": site.get("description"),
        "affiliation": {
            "@type": "CollegeOrUniversity",
            "name": "University of Michigan",
            "url": "https://umich.edu/",
        },
        "knowsAbout": site.get("research_interests") or [],
        "sameAs": [l["url"] for l in shown_links if l["url"].startswith("http")],
    }
    # keep the JSON from ever closing the surrounding <script> tag
    return json.dumps(data, indent=2, ensure_ascii=False).replace("<", "\\u003c")


def build_sitemap(site: dict, urls: list[str], today: dt.date) -> str:
    base = (site.get("url") or "").rstrip("/")
    entries = "\n".join(
        f"  <url><loc>{base}{u}</loc><lastmod>{today.isoformat()}</lastmod></url>"
        for u in sorted(set(urls))
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{entries}
</urlset>
"""


def write(rel_path: str, html: str) -> Path:
    dest = OUT / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    return dest


def strip_tags(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


# --- content collection ----------------------------------------------------

def collect_posts() -> list[dict]:
    """Read posts/*.md, newest first."""
    posts = []
    for path in sorted((ROOT / "posts").glob("*.md")):
        match = POST_NAME.match(path.stem)
        if not match:
            print(f"  ! skipped {path.name} (name must be YYYY-MM-DD-slug.md)")
            continue
        year, month, day, slug = match.groups()
        meta, body = parse_md_file(path)
        if meta.get("draft"):
            print(f"  - draft, not published: {path.name}")
            continue
        date = dt.date(int(year), int(month), int(day))
        html = render_md(body)
        posts.append({
            "title": meta.get("title", slug.replace("-", " ").capitalize()),
            "slug": slug,
            "url": f"/blog/{slug}/",
            "date": date.isoformat(),
            "date_display": date.strftime("%B %-d, %Y"),
            "sort_key": date,
            "tags": meta.get("tags") or [],
            "math": bool(meta.get("math")),
            "summary": meta.get("summary", ""),
            "description": meta.get("summary") or strip_tags(html)[:180],
            "content": html,
            "nav_active": "/blog/",
        })
    posts.sort(key=lambda p: (p["sort_key"], p["slug"]), reverse=True)
    return posts


def prepare_entry(entry: dict) -> dict:
    """Normalise one publication / talk / award entry from site.yaml."""
    item = dict(entry)
    item["authors_html"] = bold_stars(entry.get("authors", "")) if entry.get("authors") else ""
    item["shown_links"] = [l for l in (entry.get("links") or []) if l.get("url")]
    item["year_int"] = int(entry.get("year", 0) or 0)
    return item


def prepare_entries(entries) -> tuple[list[dict], list[tuple[int, list[dict]]]]:
    """Return (flat list newest-first, [(year, items), ...] newest-first)."""
    items = [prepare_entry(e) for e in (entries or [])]
    items.sort(key=lambda i: i["year_int"], reverse=True)
    grouped: dict[int, list[dict]] = {}
    for item in items:
        grouped.setdefault(item["year_int"], []).append(item)
    return items, sorted(grouped.items(), reverse=True)


# content/<stem>.md holds only the intro; the entries come from site.yaml
DATA_PAGES = {
    "publications": {"title": "Publications", "template": "publications.html"},
    "talks":        {"title": "Talks",        "template": "talks.html"},
    "awards":       {"title": "Awards",       "template": "awards.html"},
}


def build_feed(site: dict, posts: list[dict]) -> str:
    base = (site.get("url") or "").rstrip("/")
    now = dt.datetime.now(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    items = []
    for p in posts[:20]:
        pub_date = dt.datetime.combine(
            p["sort_key"], dt.time(12), dt.timezone.utc
        ).strftime("%a, %d %b %Y %H:%M:%S +0000")
        items.append(f"""    <item>
      <title>{sax.escape(p['title'])}</title>
      <link>{base}{p['url']}</link>
      <guid isPermaLink="true">{base}{p['url']}</guid>
      <pubDate>{pub_date}</pubDate>
      <description>{sax.escape(p['description'])}</description>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{sax.escape(site.get('name', ''))} — Blog</title>
    <link>{base}/blog/</link>
    <atom:link href="{base}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>{sax.escape(site.get('description', ''))}</description>
    <language>{site.get('lang', 'en')}</language>
    <lastBuildDate>{now}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""


# --- build -----------------------------------------------------------------

def build() -> None:
    site = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
    site.setdefault("news_limit", 5)

    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=False,
    )
    css = (ROOT / "assets" / "style.css").read_bytes()
    ico = (ROOT / "assets" / "favicon.svg").read_bytes()
    data = {}
    for stem in DATA_PAGES:
        entry_items, entry_groups = prepare_entries(site.get(stem))
        data[stem] = {"entries": entry_items, "groups": entry_groups}

    today = dt.date.today()
    all_links = [l for l in (site.get("links") or []) if l.get("url")]
    shown_links = [l for l in all_links if not l.get("hidden")]
    env.globals.update(
        data=data,
        person_ld=build_person_ld(site, all_links),
        asset_v=hashlib.sha256(css).hexdigest()[:8],     # cache-busting fingerprint for style.css
        favicon_v=hashlib.sha256(ico).hexdigest()[:8],   # same, for the favicon
        site=site,
        build_year=today.year,
        build_date=today.strftime("%B %Y"),
        links=shown_links,
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    made: list[str] = []

    # static pages from content/*.md
    for path in sorted((ROOT / "content").glob("*.md")):
        meta, body = parse_md_file(path)
        stem = path.stem
        content = render_md(body)

        if stem in DATA_PAGES:                          # entries come from site.yaml
            spec = DATA_PAGES[stem]
            page = {"title": meta.get("title", spec["title"]), "nav_active": f"/{stem}.html",
                    "heading": meta.get("heading"), "url": f"/{stem}.html",
                    "math": bool(meta.get("math")), "description": meta.get("description")}
            html = env.get_template(spec["template"]).render(page=page, intro=content)
            made.append(str(write(f"{stem}.html", html).relative_to(OUT)))
            continue

        if stem == "blog":                               # blog index intro only
            continue

        is_home = stem == "index"
        page = {
            "title": meta.get("title", stem.capitalize()),
            "heading": meta.get("heading"),
            "is_home": is_home,
            "math": bool(meta.get("math")),
            "description": meta.get("description"),
            "nav_active": "/" if is_home else f"/{stem}.html",
            "url": "/" if is_home else f"/{stem}.html",
        }
        template = meta.get("template") or ("home.html" if is_home else "page.html")

        news = []
        if is_home:
            for n in site.get("news") or []:
                news.append({"date": n.get("date", ""), "html": render_md(str(n.get("text", "")))})

        html = env.get_template(template).render(page=page, content=content, news=news)
        made.append(str(write("index.html" if is_home else f"{stem}.html", html).relative_to(OUT)))

    # blog
    posts = collect_posts()
    blog_meta, blog_body = ({}, "")
    if (ROOT / "content" / "blog.md").exists():
        blog_meta, blog_body = parse_md_file(ROOT / "content" / "blog.md")
    blog_page = {"title": blog_meta.get("title", "Blog"), "nav_active": "/blog/",
                 "url": "/blog/", "description": blog_meta.get("description")}
    html = env.get_template("blog_index.html").render(
        page=blog_page, intro=render_md(blog_body), posts=posts)
    made.append(str(write("blog/index.html", html).relative_to(OUT)))

    for post in posts:
        html = env.get_template("post.html").render(page=post, content=post["content"])
        made.append(str(write(f"blog/{post['slug']}/index.html", html).relative_to(OUT)))

    # assets, feed, and the flag that tells GitHub Pages not to run Jekyll
    shutil.copytree(ROOT / "assets", OUT / "assets")
    (OUT / "feed.xml").write_text(build_feed(site, posts), encoding="utf-8")

    base = (site.get("url") or "").rstrip("/")
    (OUT / "sitemap.xml").write_text(
        build_sitemap(site, [page_url(m) for m in made], today), encoding="utf-8")
    (OUT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    if (ROOT / "CNAME").exists():
        shutil.copy(ROOT / "CNAME", OUT / "CNAME")

    # static/ is copied to the site root as-is: search-engine verification files,
    # anything that must live at a fixed top-level path.
    if (ROOT / "static").is_dir():
        for item in (ROOT / "static").iterdir():
            if item.name.startswith("."):
                continue
            if item.is_dir():
                shutil.copytree(item, OUT / item.name)
            else:
                shutil.copy(item, OUT / item.name)

    missing = set()
    for html_file in OUT.rglob("*.html"):
        for src in re.findall(r'<img[^>]+src="(/assets/[^"]+)"', html_file.read_text(encoding="utf-8")):
            if not (OUT / src.lstrip("/")).exists():
                missing.add(src)
    for src in sorted(missing):
        print(f"  ! missing image: {src}  (put the file in assets/)")

    print(f"built {len(made)} pages + {len(posts)} post(s) into {OUT.relative_to(ROOT)}/")
    for name in made:
        print(f"  {name}")


def serve(port: int = 8000) -> None:
    import functools
    import http.server
    import socketserver

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"\nserving http://localhost:{port}/  (ctrl-C to stop)")
        httpd.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="serve docs/ after building")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    build()
    if args.serve:
        serve(args.port)
