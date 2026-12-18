# -*- coding: utf-8 -*-
"""
Refresh the four shelves from the services themselves.

    python tools/fetch_feeds.py            # every source
    python tools/fetch_feeds.py mayday     # just one

Each source is asked the way a visitor's browser would be, and the answer is
written to feeds/<section>.json, one snapshot per shelf:

    feeds/babel.json    Goodreads "read" shelf (the public shelf widget)
    feeds/mayday.json   Letterboxd diary/review RSS
    feeds/shkb.json     record.club activity RSS
    feeds/nymph.json    Steam owned games (Web API, needs a key)

The section builders read those snapshots. Nothing here is hand-edited: a
failed fetch leaves the previous snapshot untouched, so a broken day never
empties a page. Credentials are never written into the repository:

    ~/.steam-api-key    or $STEAM_API_KEY    (https://steamcommunity.com/dev/apikey)
    GOODREADS_USER_ID   the number in goodreads.com/user/show/<id>

Both services answer plain GET; nothing here needs a browser.
"""
import html
import json
import os
import random
import re
import string
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "feeds")

LETTERBOXD_USER = "noahisarider"
RECORDCLUB_USER = "noahisarider"
STEAM_VANITY = "NoahIsARider"
STEAM_ID = "76561198744429621"
# Noah's numeric Goodreads id (the profile slug `ratkingsyndrome` is not accepted
# by the widget endpoint). Env wins, then ~/.goodreads-user-id, then none.
def _config(name, path):
    v = os.environ.get(name, "").strip()
    if v:
        return v
    p = os.path.join(os.path.expanduser("~"), path)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            return fh.read().strip()
    return ""


GOODREADS_USER_ID = _config("GOODREADS_USER_ID", ".goodreads-user-id")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


# ---------------------------------------------------------------------------
# plumbing

def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url, timeout=30, tries=3):
    """GET a URL as bytes. Retries on network trouble and 5xx; raises otherwise."""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/xml, text/javascript, application/json, */*",
        "Accept-Language": "en-US,en;q=0.9",
    })
    last = None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as ex:
            last = ex
            if ex.code < 500 and ex.code != 429:
                raise
        except Exception as ex:  # noqa: BLE001 - network stack raises many shapes
            last = ex
        time.sleep(2 + 3 * attempt)
    raise RuntimeError(f"GET {url} failed: {last}")


def save(section, payload):
    """write the snapshot; if the items are byte-for-byte what is already on disk,
    leave the file alone so a rebuild with no new activity keeps the tree clean."""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, section + ".json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            if old.get("items") == payload.get("items"):
                return path, False
        except Exception:  # noqa: BLE001 - a corrupt snapshot gets overwritten
            pass
    payload = dict(payload)
    payload["fetched"] = now_iso()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)
    return path, True


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = re.sub(r"</p>\s*<p>", "\n\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def day(pubdate):
    """'Fri, 6 Nov 2026 04:13:28 +1300' -> '2026-11-06' in the feed's own zone."""
    try:
        return parsedate_to_datetime(pubdate).date().isoformat()
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------------------
# letterboxd — the diary and the reviews, as RSS

def parse_letterboxd(raw):
    ns = {"letterboxd": "https://letterboxd.com"}
    root = ET.fromstring(raw)
    items = []
    for it in root.findall("./channel/item"):
        def field(tag):
            return (it.findtext(tag, namespaces=ns) or "").strip()
        desc = it.findtext("description") or ""
        desc = re.sub(r"<img[^>]*>", "", desc)          # no posters on this site
        text = strip_tags(desc)
        text = re.sub(r"^This review may contain spoilers\.\s*", "", text)
        # Letterboxd writes this line when a film was logged without a review
        text = re.sub(r"^Watched on [A-Z][a-z]+day [A-Z][a-z]+ \d{1,2}, \d{4}\.$", "", text).strip()
        rating = field("letterboxd:memberRating")
        items.append({
            "title": field("letterboxd:filmTitle") or field("title"),
            "year": field("letterboxd:filmYear"),
            "url": field("link"),
            "rating": float(rating) if rating else None,
            "liked": field("letterboxd:memberLike").lower() == "yes",
            "watched": field("letterboxd:watchedDate"),
            "rewatch": field("letterboxd:rewatch").lower() == "yes",
            "published": day(field("pubDate")),
            "review": text,
        })
    return items


def fetch_letterboxd():
    url = f"https://letterboxd.com/{LETTERBOXD_USER}/rss/"
    items = parse_letterboxd(fetch(url))
    return {"source": url, "ok": True, "items": items}


# ---------------------------------------------------------------------------
# record.club — activity RSS

RC_RELEASE = re.compile(
    r"^(?P<who>.+?) added an album to (?:his|her|their) (?P<where>rotation|Top 5): "
    r"'(?P<album>.+?)' by (?P<artist>.+)$")
RC_ARTIST = re.compile(r"^(?P<who>.+?) followed an artist: (?P<artist>.+)$")


def parse_recordclub(raw):
    root = ET.fromstring(raw)
    items = []
    for it in root.findall("./channel/item"):
        title = strip_tags(it.findtext("title") or "").replace("\n", " ")
        link = (it.findtext("link") or "").strip()
        item = {"title": title, "url": link, "published": day(it.findtext("pubDate") or "")}
        m = RC_RELEASE.match(title)
        if m:
            item.update(kind="release", where=m.group("where"),
                        album=m.group("album"), artist=m.group("artist"))
        else:
            m = RC_ARTIST.match(title)
            if m:
                item.update(kind="artist", where="followed", artist=m.group("artist"))
            else:
                item.update(kind="other", where="", album="", artist="")
        items.append(item)
    return items


def fetch_recordclub():
    url = f"https://record.club/{RECORDCLUB_USER}/rss"
    items = parse_recordclub(fetch(url))
    return {"source": url, "ok": True, "items": items}


# ---------------------------------------------------------------------------
# goodreads — the public shelf widget (/review/custom_widget/<user id>)

# the cover is asked for only so the book id can be read out of its file name;
# the page itself prints no covers
GR_WIDGET = ("https://www.goodreads.com/review/custom_widget/{uid}"
             "?shelf=read&num_books=200&sort=date_read&order=d"
             "&show_author=1&show_title=1&show_rating=1&show_cover=1"
             "&widget_id={wid}")
_JS_ESCAPES = (('\\"', '"'), ("\\'", "'"), ("\\/", "/"), ("\\n", "\n"),
               ("\\r", ""), ("\\t", " "), ("\\\\", "\\"))


def _widget_text(fragment):
    text = re.sub(r"<[^>]+>", "", fragment or "")
    for _ in range(3):                      # Goodreads escapes some names twice
        decoded = html.unescape(text)
        if decoded == text:
            break
        text = decoded
    return text.strip()


def parse_goodreads(js_text):
    """The endpoint answers with `var widget_code = '<escaped html>'`."""
    if "widget is not correct" in js_text or "widget_code" not in js_text:
        raise RuntimeError("goodreads widget: not correct (unknown or non-public user id)")
    page = js_text
    for a, b in _JS_ESCAPES:
        page = page.replace(a, b)
    parts = page.split("gr_custom_each_container_")
    if len(parts) < 2:
        raise RuntimeError("goodreads widget: no books in the answer")
    items = []
    for chunk in parts[1:]:
        def grab(pat):
            m = re.search(pat, chunk, re.S)
            return _widget_text(m.group(1)) if m else ""
        title = grab(r'class="gr_custom_title_[^"]*">\s*<a[^>]*>(.*?)</a>')
        author = grab(r'class="gr_custom_author_[^"]*">\s*by\s*<a[^>]*>(.*?)</a>')
        if not title:
            continue
        rating = len(re.findall(r"gr_flat_red_star_active", chunk))
        cover = re.search(r'src="([^"]+)"', chunk) or re.search(r"src=([^ >]+)", chunk)
        book = ""
        if cover:
            m = re.search(r"/books/(?:\d+l/)?(\d+)", cover.group(1))
            if m:
                book = f"https://www.goodreads.com/book/show/{m.group(1)}"
        review = re.search(r"/review/show/(\d+)", chunk)
        items.append({
            "title": title,
            "author": author,
            "rating": rating or None,
            "url": book or (f"https://www.goodreads.com/review/show/{review.group(1)}"
                            if review else ""),
        })
    return items


def fetch_goodreads():
    if not GOODREADS_USER_ID:
        raise RuntimeError("GOODREADS_USER_ID is not set")
    wid = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(10))
    url = GR_WIDGET.format(uid=GOODREADS_USER_ID, wid=wid)
    items = parse_goodreads(fetch(url).decode("utf-8", "replace"))
    return {"source": url.split("?")[0], "ok": True, "items": items}


# ---------------------------------------------------------------------------
# steam — owned games, with playtime

def steam_key():
    return _config("STEAM_API_KEY", ".steam-api-key")


def fetch_steam():
    key = steam_key()
    if not key:
        raise RuntimeError("no Steam Web API key (~/.steam-api-key or $STEAM_API_KEY)")
    # include_played_free_games: the Steam profile counts 23 "in library", but Blender
    # and Marvel Rivals carry playtime here and Noah wrote a note for Marvel Rivals, so
    # the shelf takes the wider list (25) to keep the notes on its own games.
    url = ("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"
           f"?key={key}&steamid={STEAM_ID}&include_appinfo=1"
           "&include_played_free_games=1&format=json")
    data = json.loads(fetch(url).decode("utf-8", "replace"))
    games = data.get("response", {}).get("games") or []
    if not games:
        raise RuntimeError("steam: empty owned-games answer (profile game details private?)")
    items = []
    for g in games:
        last = g.get("rtime_last_played") or 0
        items.append({
            "appid": g["appid"],
            "name": g.get("name", ""),
            "hours": round((g.get("playtime_forever") or 0) / 60.0, 1),
            "hours_2weeks": round((g.get("playtime_2weeks") or 0) / 60.0, 1),
            "last_played": (datetime.fromtimestamp(last, timezone.utc).date().isoformat()
                            if last else ""),
            "url": f"https://store.steampowered.com/app/{g['appid']}/",
            "icon": g.get("img_icon_url", ""),
        })
    items.sort(key=lambda g: g["name"].lower())
    return {"source": "https://api.steampowered.com/IPlayerService/GetOwnedGames",
            "ok": True, "count": len(items), "items": items}


# ---------------------------------------------------------------------------

SOURCES = [
    ("mayday", fetch_letterboxd, 10 * 3),
    ("shkb", fetch_recordclub, 15 * 3),
    ("babel", fetch_goodreads, 100 * 3),
    ("nymph", fetch_steam, 60 * 3),
]


def main(argv):
    wanted = set(argv[1:])
    failures = 0
    for section, fn, _budget in SOURCES:
        if wanted and section not in wanted:
            continue
        try:
            payload = fn()
        except Exception as ex:  # noqa: BLE001
            failures += 1
            print(f"{section:8s} FAILED  {ex}  (previous snapshot kept)")
            continue
        path, changed = save(section, payload)
        print(f"{section:8s} ok      {len(payload['items']):3d} items "
              f"{'-> ' + os.path.relpath(path, ROOT) if changed else '(unchanged)'}")
    return 1 if failures and len(wanted | {s for s, _, _ in SOURCES}) == failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
