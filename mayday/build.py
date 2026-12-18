# -*- coding: utf-8 -*-
"""
MAYDAY site builder, run as part of the merged home site.
    python build.py       ->  writes ../site/MAYDAY/  (published at /MAYDAY/)

Source of truth is data/films.json, which is generated from the Letterboxd export
(see tools/build-films-from-export.py). Ratings and reviews are the author's own.
Design: type, whitespace and blue links. No rules, no boxes, no images.
"""
import html
import json
import os
import shutil
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(ROOT, "..", "site", "MAYDAY"))
DATA = os.path.join(ROOT, "data", "films.json")
FEED = os.path.normpath(os.path.join(ROOT, "..", "feeds", "mayday.json"))
ASSETS = os.path.join(ROOT, "assets")

_BASE = os.environ.get("SITE_URL", "https://noahisarider.srht.site").rstrip("/")
SITE_URL = _BASE + "/MAYDAY"
CLEAN_URL = SITE_URL.replace("https://", "").replace("http://", "")  # used only in og:desc
TAGLINE = ("It is said that once a pilot has issued the MAYDAY distress signal three times, "
           "the probability of survival is almost zero.")
REPO = "https://git.sr.ht/~noahisarider/now/tree/master/item/mayday"
LETTERBOXD = "https://letterboxd.com/noahisarider/"


def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def soft(url):
    """display text for a url, with <wbr> after each slash so narrow screens break it at
    the separators. <wbr> is markup, not a character, so a copied url stays clean."""
    return e(url).replace("/", "/<wbr>")


def stars(rating):
    if rating is None:
        return ""
    n = int(rating)
    half = "½" if (rating - n) >= 0.5 else ""
    return "★" * n + half


def status(f):
    """what to print where the score goes: stars, or 'liked', or nothing at all"""
    if f["rating"]:
        return stars(f["rating"])
    return "liked" if f.get("liked") else ""


def exposed(url):
    """the link text: the address as you would read it out loud, without the scheme"""
    return soft(url.replace("https://", ""))


MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")


def pretty_date(iso):
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return f"{d} {MONTHS[m - 1]} {y}"


def paras(text):
    """a blank line in a review is a paragraph break"""
    if not text:
        return []
    norm = text.replace(chr(13) + chr(10), chr(10)).replace(chr(13), chr(10))
    return [c.strip() for c in norm.split(chr(10) + chr(10)) if c.strip()]


def layout(*, title, desc, p, body, path, indexable=True):
    url = f"{SITE_URL}/{path}" if path else f"{SITE_URL}/"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#ffffff">
<meta name="author" content="noahisarider">
{f'<meta name="robots" content="noindex">' if not indexable else ''}
<link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{p}assets/style.css">
</head>
<body>
<div class="shell">
{body}
</div>
</body>
</html>
"""


def footer(p):
    return f"""<footer class="foot">
  <p class="signal">MAYDAY MAYDAY MAYDAY</p>
  <ul>
    <li><a href="{p}">the films log</a></li>
    <li><a href="{p}about/">about this page</a></li>
    <li><a href="{p}..">now</a></li>
    <li><a href="{p}../shkb/">records</a></li>
    <li><a href="{e(REPO)}">source repository</a></li>
  </ul>
  <p class="meta">compiled by <a href="{e(LETTERBOXD)}" rel="me">noahisarider</a> · film data from
  Letterboxd and Wikidata · built {date.today().isoformat()} · no cookies, no trackers</p>
</footer>"""


def masthead(films, profile):
    rated = [f for f in films if f["rating"]]
    years = sorted(f["year"] for f in films)
    return f"""<header class="mast">
  <h1 class="mark">MAYDAY</h1>
  <p class="quote">{e(TAGLINE)}</p>
  <p class="stats">{len(films)} films on the list. {len(rated)} I have rated,
  {sum(1 for f in films if f['rating'] == 5)} of them five stars, and
  {sum(1 for f in films if f['review'])} I wrote something about. {years[0]} to {years[-1]}.</p>
</header>"""


def page_manifest(films, profile, ratings, sub=False):
    entries = []
    for f in films:
        hay = " ".join(filter(None, [f["title"], str(f["year"]), f.get("director"),
                                     f.get("country"), f.get("review")]))
        meta = " · ".join(filter(None, [
            status(f),
            f.get("director"),
            f.get("country"),
            f"{f['runtime']} min" if f.get("runtime") else None,
        ]))
        review = ""
        if f.get("review"):
            ps = "".join(f"<p>{e(p)}</p>" for p in paras(f["review"]))
            review = f'      <blockquote class="review">{ps}</blockquote>\n'
        lb = f.get("letterboxd_url")
        link = (f'<a class="url" href="{e(lb)}" rel="noopener">{exposed(lb)}</a>'
                if lb else "")
        entries.append(f"""  <li class="entry" data-rating="{f['rating'] if f['rating'] is not None else ''}"
      data-liked="{'1' if f['liked'] else '0'}" data-hay="{e(hay)}">
    <div class="no">{f['n']:02d}</div>
    <div>
      <div class="head">
        <span class="name">{e(f['title'])}
          <span class="year">{f['year']}</span></span>
        {link}
      </div>
      <div class="meta">{e(meta)}</div>
{review}    </div>
  </li>""")

    chips = "".join(
        f'<button class="chip" type="button" data-rating="{r}" aria-pressed="false">'
        f'{stars(r)}</button>' for r in ratings)
    pre = "../" if sub else "./"
    frozen = (f'<p class="top"><a href="{pre}">← the films log</a>'
              f'<span class="selfurl">manifest, frozen 22 november 2026</span></p>\n'
              if sub else "")
    body = frozen + masthead(films, profile) + f"""
<section class="controls">
  <label class="field"><span class="lab">search</span>
    <input id="q" type="search" autocomplete="off"
           placeholder="title, director, country, or words from a review"
           aria-label="Search films"></label>
  <p class="chips" id="chips"><span class="lab">rating</span>{chips}
    <button class="chip" type="button" data-liked="1" aria-pressed="false">liked</button></p>
</section>
<p class="count" id="count">showing {len(films)} of {len(films)} films</p>
<ol class="entries">
{chr(10).join(entries)}
</ol>
<p class="empty" id="empty" hidden>Nothing here answers to that. Try fewer words, or clear
the filters.</p>
<script src="{pre}assets/app.js" defer></script>
{footer(pre)}"""
    return layout(title="MAYDAY — a films manifest",
                  desc=("Everything I have watched, scored where I scored it and blank where "
                        "I did not. " + TAGLINE),
                  p="../" if sub else "./", path="manifest/" if sub else "", body=body)


def page_feed(feed):
    """the live manifest: the newest entries of the Letterboxd diary feed. Same
    entry grammar as the full manifest, no search, no filters, no numbering past
    the end of the page."""
    entries = []
    for n, f in enumerate(feed["items"], start=1):
        meta_bits = [status(f)]
        if f.get("watched"):
            meta_bits.append(f"watched {pretty_date(f['watched'])}")
        elif f.get("published"):
            meta_bits.append(f"logged {pretty_date(f['published'])}")
        if f.get("rewatch"):
            meta_bits.append("rewatch")
        meta = " · ".join(b for b in meta_bits if b)
        review = ""
        if f.get("review"):
            ps = "".join(f"<p>{e(p)}</p>" for p in paras(f["review"]))
            review = f'      <blockquote class="review">{ps}</blockquote>\n'
        lb = f.get("url")
        link = (f'<a class="url" href="{e(lb)}" rel="noopener">{exposed(lb)}</a>'
                if lb else "")
        entries.append(f"""  <li class="entry">
    <div class="no">{n:02d}</div>
    <div>
      <div class="head">
        <span class="name">{e(f['title'])}
          <span class="year">{e(f.get('year') or '')}</span></span>
        {link}
      </div>
      <div class="meta">{e(meta)}</div>
{review}    </div>
  </li>""")

    body = f"""<header class="mast">
  <h1 class="mark">MAYDAY</h1>
  <p class="quote">{e(TAGLINE)}</p>
  <p class="stats">The newest entries from my Letterboxd diary, newest first. Everything I
  have watched, scored and written about lives at
  <a href="{e(LETTERBOXD)}">letterboxd.com/noahisarider</a>.
  Refreshed {e(pretty_date(feed['fetched']))}.</p>
</header>
<ol class="entries">
{chr(10).join(entries)}
</ol>
{footer('./')}"""
    return layout(title="MAYDAY — a films log",
                  desc=("The newest entries in my Letterboxd diary, scored where I scored "
                        "them. " + TAGLINE),
                  p="./", path="", body=body)


def page_about(feed, films, profile):
    items = feed["items"]
    rated = sum(1 for f in items if f.get("rating"))
    body = f"""<p class="top"><a href="../">← the films log</a><span class="selfurl">about</span></p>
<div class="doc">
  <section>
    <h2>What this is</h2>
    <p>The newest entries of my Letterboxd diary, newest first, mirrored from Letterboxd's own
       feed every time this site is built. {len(items)} of them today, {rated} carrying a score. Everything
       I have watched, scored and written about lives at
       <a href="{e(LETTERBOXD)}">letterboxd.com/noahisarider</a>, which is the real list;
       the page you are on is the last page of it.</p>
    <p>{e(profile['bio'])}</p>
  </section>
  <section>
    <h2>How a film gets in</h2>
    <ul>
      <li>I log it on Letterboxd. That is the only rule, and nothing is chosen by hand here.</li>
      <li>The stars, the <span class="k">liked</span> and the notes are mine, and they are missing
        where I did not give them.</li>
      <li>The feed is asked for a fresh answer on every build, so a film shows up the day
        Letterboxd publishes it — no export, no hand edit, no lag beyond the build itself.</li>
    </ul>
  </section>
  <section>
    <h2>Reading it</h2>
    <ul>
      <li>the number — position on the page, newest first</li>
      <li>the stars — my own score: {stars(5)}, {stars(4.5)}, {stars(4)}, {stars(3.5)}, {stars(3)}</li>
      <li><span class="k">liked</span> — liked on Letterboxd without giving it a score</li>
      <li>the date — when I watched it, or when it was logged if there is no watch date</li>
      <li>the blue address on each line — that film's page on Letterboxd, spelled out</li>
    </ul>
  </section>
  <section>
    <h2>About the site</h2>
    <p>One column of type, no rules, no boxes, no images, and no colour except the links, which
       are blue because that is what links are. It is a static page built from one snapshot of
       the feed and published on sourcehut pages. The fonts are served from this domain, so
       loading a page asks nobody else for anything.</p>
    <p>The scores and the notes are mine, which is to say they are opinions, and you are allowed
       to disagree with them loudly. Reviews written in Chinese are translated to English in
       the feed, as they are on Letterboxd.</p>
  </section>
  <section>
    <h2>Where to find things</h2>
    <ul>
      <li><a href="{e(LETTERBOXD)}">Letterboxd</a> — everything I have watched</li>
      <li><a href="../manifest/">the manifest</a> — the earlier full list: {len(films)} films with
        credits from Wikidata, frozen on 22 november 2026</li>
      <li><a href="{e(REPO)}">Source repository</a> — this site, and the list as one JSON file</li>
      <li><a href="../films.json">films.json</a> — that manifest, machine-readable</li>
    </ul>
  </section>
</div>
{footer('../')}"""
    return layout(title="About — MAYDAY",
                  desc="What this films log is, where the feed comes from, and how the site is built.",
                  p="../", path="about/", body=body)


def page_404(films, profile, ratings):
    body = f"""<p class="top"><a href="/MAYDAY/">← the manifest</a><span class="selfurl">404</span></p>
<div class="doc">
  <section>
    <h2>Nothing at this address</h2>
    <p>The page you asked for is not on the manifest. Check the spelling, or go back to the list.</p>
    <p><a href="/MAYDAY/">the manifest</a></p>
  </section>
</div>
""" + footer("/MAYDAY/")
    return layout(title="404 — MAYDAY", desc="Page not found.", p="/MAYDAY/",
                  path="404.html", body=body, indexable=False)


def main():
    data = json.load(open(DATA, encoding="utf-8"))
    films, profile, ratings = data["films"], data["profile"], data["ratings"]
    feed = (json.load(open(FEED, encoding="utf-8")) if os.path.exists(FEED)
            else {"items": [], "fetched": date.today().isoformat()})

    if os.path.isdir(SRC):
        shutil.rmtree(SRC)

    shutil.copytree(os.path.join(ASSETS, "fonts"), os.path.join(SRC, "assets", "fonts"))
    for f in ("style.css", "app.js"):
        shutil.copy(os.path.join(ASSETS, f), os.path.join(SRC, "assets", f))
    shutil.copy(os.path.join(ASSETS, "favicon.svg"), os.path.join(SRC, "favicon.svg"))

    def w(path, text):
        full = os.path.join(SRC, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w", encoding="utf-8").write(text)

    has_feed = bool(feed["items"])
    w("index.html", page_feed(feed) if has_feed else page_manifest(films, profile, ratings))
    w("about/index.html", page_about(feed, films, profile))
    w("404.html", page_404(films, profile, ratings))
    if has_feed:
        # the full manifest is no longer the front page; the last export of it stays
        # readable, frozen, one directory down
        w("manifest/index.html", page_manifest(films, profile, ratings, sub=True))
        w("manifest/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"  <url><loc>{SITE_URL}/manifest/</loc></url>\n</urlset>\n")
    urls = [f"{SITE_URL}/", f"{SITE_URL}/about/"]
    if has_feed:
        urls.append(f"{SITE_URL}/manifest/")
    w("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
      "".join(f"  <url><loc>{e(u)}</loc></url>\n" for u in urls) + "</urlset>\n")
    w("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    # the published data file keeps every field except the Chinese originals: the site
    # itself is all english, and review_zh is kept in the repository, not on the web.
    public = json.loads(json.dumps(data))
    for f in public["films"]:
        f.pop("review_zh", None)
    w("films.json", json.dumps(public, ensure_ascii=False, indent=1) + "\n")

    pages = sum(len(fs) for _, _, fs in os.walk(SRC))
    size = sum(os.path.getsize(os.path.join(d, f))
               for d, _, fs in os.walk(SRC) for f in fs)
    if has_feed:
        print(f"built {pages} files, {size/1024:.0f} KiB into {SRC} "
              f"({len(feed['items'])} entries from letterboxd, fetched {feed['fetched']}; "
              f"frozen manifest of {len(films)} films at /manifest/)")
    else:
        print(f"built {pages} files, {size/1024:.0f} KiB into {SRC} "
              f"({len(films)} films on one page, {sum(1 for f in films if f.get('review'))} reviews, "
              f"index + about only)")


if __name__ == "__main__":
    main()
