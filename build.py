# -*- coding: utf-8 -*-
"""
noahisarider — the now page at the root of the sourcehut site.

    python build.py      ->  writes ./site/  (what gets published)

Content lives in data/now.json. Edit that, re-run, done.
When you change something, add a line to "changelog": the newest entry is what the
RSS feed shows as the current state, the older ones stay in the feed as history.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "site")
DATA = os.path.join(ROOT, "data", "now.json")
ASSETS = os.path.join(ROOT, "assets")

SITE_URL = os.environ.get("SITE_URL", "https://noahisarider.srht.site")
FEED_TITLE = "noahisarider — what I am doing right now"
FEED_DESC = "What I am working on, watching and listening to, updated when it changes."


def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def rich(text):
    """inline links only: [label](url) -> <a>"""
    out = e(text)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                  lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', out)


def body_html(now):
    parts = []
    if now.get("summary"):
        parts.append(f'<p class="lead summary">{rich(now["summary"])}</p>')
    for s in now["sections"]:
        if s.get("items"):
            lis = "".join(f"<li>{rich(i)}</li>" for i in s["items"])
            inner = f'<ul class="items">{lis}</ul>'
        else:
            inner = f'<p class="lead">{rich(s.get("body", ""))}</p>'
        parts.append(f'<section>\n  <h2 class="label">{e(s["label"])}</h2>\n  {inner}\n</section>')
    return "\n".join(parts)


def footer_html(now):
    parts = []
    for l in now["footer"]:
        if l.get("href") == "_br_":
            parts.append("<br>")
        else:
            parts.append(f'<a href="{e(l["href"])}">{e(l["label"])}</a>')
    return f'<footer class="foot">{"".join(parts)}</footer>'


def pretty_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    months = ("january", "february", "march", "april", "may", "june", "july",
              "august", "september", "october", "november", "december")
    return f"{d} {months[m - 1]} {y}"


def page_index(now, build_date):
    desc_meta = ""
    if now.get("summary"):
        desc_meta = (f'<meta name="description" content="{e(now["summary"])}">\n'
                     f'<meta property="og:description" content="{e(now["summary"])}">\n')
    body = f"""<header class="mast">
  <p class="name">{e(now['name'])}</p>
  <p class="stamp">last updated {e(pretty_date(now['updated']))}</p>
</header>
{body_html(now)}
{footer_html(now)}"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(now['name'])}</title>
{desc_meta}<link rel="canonical" href="{SITE_URL}/">
<link rel="me" href="https://noahisarider.github.io/">
<link rel="me" href="https://noahisarider.gitlab.io/">
<link rel="me" href="https://noahisarider.codeberg.page/">
<link rel="me" href="https://noahisarider.pages.dev/">
<link rel="alternate" type="application/rss+xml" title="{e(FEED_TITLE)}" href="{SITE_URL}/feed.xml">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(now['name'])}">
<meta property="og:url" content="{SITE_URL}/">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#ffffff">
<meta name="author" content="noahisarider">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="shell">
{body}
</div>
</body>
</html>
"""


def rss_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    weekday = days[date(y, m, d).weekday()]
    return f"{weekday}, {d:02d} {months[m - 1]} {y} 12:00:00 +0000"


def page_feed(now, build_date):
    """one item per changelog entry, newest first. the newest carries the full page."""
    current = body_html(now)
    items = []
    total = len(now["changelog"])
    for i, entry in enumerate(reversed(now["changelog"])):
        note = entry.get("note", "updated")
        desc = current if i == 0 else f"<p>{e(note)}</p>"
        # the newest item owns the bare date anchor. older entries get their stable
        # changelog index appended, so same-day entries never collide.
        j = total - 1 - i
        anchor = entry["date"] if i == 0 else f"{entry['date']}-{j}"
        guid = f"{SITE_URL}/#{anchor}"
        items.append(f"""  <item>
    <title>{e(note)}</title>
    <link>{SITE_URL}/</link>
    <guid isPermaLink="false">{e(guid)}</guid>
    <pubDate>{rss_date(entry['date'])}</pubDate>
    <description>{e(desc)}</description>
  </item>""")
    newest = now["changelog"][-1]["date"] if now["changelog"] else now["updated"]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>{e(FEED_TITLE)}</title>
  <link>{SITE_URL}/</link>
  <description>{e(FEED_DESC)}</description>
  <language>en</language>
  <lastBuildDate>{rss_date(newest)}</lastBuildDate>
  <atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
</channel>
</rss>
"""


def build_section(directory):
    """a sibling manifest builds into its own folder under site/ (mayday, shkb)"""
    script = os.path.join(ROOT, directory, "build.py")
    if os.path.exists(script):
        subprocess.run([sys.executable, script], check=True)


def apply_feed_lines(now):
    """the two one-line pointers on the front page follow the feed snapshots, so the
    now page never needs an edit just because the last film or record changed."""
    def items(name):
        path = os.path.join(ROOT, "feeds", name + ".json")
        if not os.path.exists(path):
            return None
        return json.load(open(path, encoding="utf-8")).get("items")

    films = items("mayday")
    albums = items("shkb")
    for s in now["sections"]:
        if s.get("label") == "watching" and films:
            f = films[0]
            if f.get("title") and f.get("url"):
                s["body"] = f"[{f['title']}]({f['url']})"
        elif s.get("label") == "listening" and albums:
            a = next((x for x in albums if x.get("kind") == "release"), None)
            if a:
                s["body"] = f"[{a['album']}]({a['url']})"


def refresh_feeds():
    """ask Letterboxd, record.club, Goodreads and Steam for a fresh snapshot before
    building. A source that fails keeps its previous snapshot and the build goes on,
    so a page is never emptied by a bad morning on the other side."""
    if os.environ.get("SKIP_FEEDS"):
        print("feeds: skipped (SKIP_FEEDS set)")
        return
    script = os.path.join(ROOT, "tools", "fetch_feeds.py")
    if os.path.exists(script):
        subprocess.run([sys.executable, script])


def favicon():
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<text x="16" y="24" text-anchor="middle" fill="#000"'
            ' font-family="Courier New, monospace" font-size="26" font-weight="bold">n</text>'
            '</svg>')


def main():
    now = json.load(open(DATA, encoding="utf-8"))
    build_date = date.today().isoformat()
    refresh_feeds()
    apply_feed_lines(now)

    if os.path.isdir(SRC):
        shutil.rmtree(SRC)
    os.makedirs(SRC)
    shutil.copytree(os.path.join(ASSETS, "fonts"), os.path.join(SRC, "assets", "fonts"))
    shutil.copy(os.path.join(ASSETS, "style.css"), os.path.join(SRC, "assets", "style.css"))
    open(os.path.join(SRC, "favicon.svg"), "w", encoding="utf-8").write(favicon())
    open(os.path.join(SRC, "index.html"), "w", encoding="utf-8").write(
        page_index(now, build_date))
    open(os.path.join(SRC, "feed.xml"), "w", encoding="utf-8").write(
        page_feed(now, build_date))
    open(os.path.join(SRC, "robots.txt"), "w", encoding="utf-8").write(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    open(os.path.join(SRC, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE_URL}/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/MAYDAY/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/MAYDAY/about/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/MAYDAY/manifest/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/shkb/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/babel/</loc></url>\n"
        f"  <url><loc>{SITE_URL}/nymph/</loc></url>\n</urlset>\n")

    build_section("mayday")
    build_section("shkb")
    build_section("babel")
    build_section("nymph")

    size = sum(os.path.getsize(os.path.join(d, f))
               for d, _, fs in os.walk(SRC) for f in fs)
    print(f"built site/ — {size/1024:.0f} KiB total, updated {now['updated']}, "
          f"{len(now['changelog'])} feed item(s)")


if __name__ == "__main__":
    main()
