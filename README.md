# now

The page at <https://noahisarider.srht.site/> — what I am working on, watching and
listening to. One narrow column of text, no rules, no boxes, no images, no navigation.
Updated when something changes, with an RSS feed for whoever wants it.

The four shelves under it are no longer hand-kept lists. Each one is a feed the build
reads from the service itself, with a link at the top back to the full list on that
service, so nothing has to be exported or edited by hand.

## Layout

```
data/now.json            the now page. edit this for the front page.
build.py                 refreshes the feeds, then calls babel/, nymph/, mayday/
                         and shkb/build.py and writes the whole site/
tools/fetch_feeds.py     asks Letterboxd, record.club, Goodreads and Steam for a snapshot
feeds/*.json             the snapshots it writes; one per shelf, committed so an
                         offline build still has yesterday's data
assets/style.css         the design: one narrow column, black on white, blue links
assets/fonts/            Special Elite + Courier Prime, self-hosted, OFL 1.1
babel/                   the books feed, served at /babel/   (Goodreads read shelf)
babel/data/books.json    the old full reading list, kept as a fallback
babel/tools/translations.py  CJK title/author → English, used by the feed too
nymph/                   the games shelf, served at /nymph/  (Steam owned games)
nymph/data/games.json    the hand-written game notes, matched onto the Steam list
mayday/                  the films feed, served at /MAYDAY/  (Letterboxd diary RSS)
mayday/data/films.json   the frozen full manifest, still served at /MAYDAY/manifest/
shkb/                    the records feed, served at /shkb/  (record.club activity RSS)
site/                    generated output, not in git, this is what gets published
publish.sh               build + upload everything in one tarball
tools/git-hooks/pre-push the same thing, run on every push
```

## The feeds

`python tools/fetch_feeds.py` (run for you by `build.py`) makes one plain GET per
source. A source that fails keeps its previous snapshot and the build carries on, so a
bad morning on one service never empties a page.

| shelf  | source | how |
|--------|--------|-----|
| babel  | Goodreads `read` shelf | `/review/custom_widget/<user id>` — the shelf widget, the last public door; the shelf RSS was retired in 2026 |
| MAYDAY | Letterboxd diary | `letterboxd.com/noahisarider/rss/` |
| shkb   | record.club activity | `record.club/noahisarider/rss` |
| nymph  | Steam library | `IPlayerService/GetOwnedGames` — every game owned, playtime included |

Two secrets, both optional, both outside the repository:

- `~/.steam-api-key` or `$STEAM_API_KEY` — a free Web API key from
  <https://steamcommunity.com/dev/apikey>. Without it nymph falls back to the
  hand-written shelf.
- `GOODREADS_USER_ID` — the number in `goodreads.com/user/show/<id>`. Without it babel
  falls back to `babel/data/books.json`.

In CI they come from the GitHub repository settings (`STEAM_API_KEY` secret,
`GOODREADS_USER_ID` variable); the GitHub workflow runs `build.py` daily on a cron,
deploys to GitHub Pages and uploads the same tarball to sourcehut pages.

On this machine the network needs the proxy for Letterboxd and record.club:
`export https_proxy=http://127.0.0.1:7890 http_proxy=http://127.0.0.1:7890`.
`SKIP_FEEDS=1 python build.py` builds from the committed snapshots and touches no
network at all.

## Editing

Change `data/now.json`, then `python build.py`.

```json
{
  "updated": "2026-10-07",
  "name": "noahisarider",
  "summary": "one line at the top",
  "sections": [
    { "label": "work", "items": ["one bullet", "another bullet"] },
    { "label": "watching", "body": "plain text, with [a link](https://example.com) if you want" }
  ],
  "footer": [ { "label": "rss", "href": "feed.xml" } ],
  "changelog": [ { "date": "2026-10-07", "note": "first version" } ]
}
```

- A section with `items` renders as a bulleted list, one with `body` as a paragraph.
- `summary` is optional, a lead line under the masthead when present, nothing when absent.
- Links are inline only: `[text](url)`. Nothing else is parsed.
- **When you change something, add a line to `changelog`.** The newest entry becomes the
  top item in `feed.xml` and carries the full current text, so subscribers see the update.
  Older entries stay in the feed with their note.

`babel`, `nymph` and `shkb` each carry a `DESIGN.md` for the page they render. The only
hand-written prose left on a shelf is `nymph/data/games.json` (the notes that sit on a
game in the Steam list) and `mayday/data/films.json` (the frozen manifest).

## Publishing

`noahisarider.srht.site/` is one site in one repository. The now page is at the root,
the films manifest at `/MAYDAY/`, the records manifest at `/shkb/`, the books at
`/babel/` and the games at `/nymph/`.

The build writes all of them into one `site/` tree, so `publish.sh` makes one tarball and
one upload. A publish still replaces the whole site at the server, but the replacement
contains every subdirectory already, so nothing gets wiped and nothing has to be sent a
second time.

```sh
./publish.sh          # uses ~/.srht-token
```

The GitHub `pages` workflow does the same on every push and once a day on its cron:
build, deploy to GitHub Pages, upload the same tarball to sourcehut pages.

The old full film manifest can still be regenerated from a Letterboxd export with
`python mayday/tools/build-films-from-export.py <letterboxd-export.zip>`, and the record
list from a record.club export with
`python shkb/tools/build-releases-from-export.py <record-club-export.zip>`; both write
into `data/*.json` and are only needed if the frozen lists have to be rebuilt.

On push, once installed:

```sh
cp tools/git-hooks/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
```

The token needs `pages.sr.ht/PAGES:RW`, from
<https://meta.sr.ht/oauth2/personal-token>. builds.sr.ht would be the official route, but it
refuses free accounts.

## Notes

- No cookies, no trackers, no external requests from the page itself. Fonts are served
  from this domain. The feeds are read at build time, not in the browser.
- `assets/fonts/` is under the SIL Open Font License 1.1.
