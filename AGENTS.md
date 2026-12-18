# AGENTS.md

## Commands

| Task | Command |
|------|---------|
| Build whole site (refreshes the four feeds first) | `python build.py` |
| Build with no network, from the committed snapshots | `SKIP_FEEDS=1 python build.py` |
| Refresh only the feeds | `python tools/fetch_feeds.py [babel mayday shkb nymph]` |
| Local preview | `python -m http.server 8799 --directory site` |
| Rebuild books data | `python babel/tools/build-books-from-goodreads.py <goodreads_library_export.csv>` |

No package manager, no lint config, no tests. Python 3 standard library only.

## The shelves are feeds

`tools/fetch_feeds.py` writes `feeds/<section>.json` for babel (Goodreads shelf
widget), MAYDAY (Letterboxd RSS), shkb (record.club RSS) and nymph (Steam
`GetOwnedGames`). `build.py` runs it before building; a source that fails keeps its
old snapshot so a page is never emptied. `feeds/*.json` are committed on purpose.

Secrets never enter the repo: `~/.steam-api-key` or `$STEAM_API_KEY` for Steam, and
`GOODREADS_USER_ID` (the numeric id, not the profile slug) for Goodreads. Without them
those two shelves fall back to the old hand-baked data (`babel/data/books.json`,
`nymph/data/games.json`). Letterboxd and record.club need no credential;
on Noah's machine they only answer through `http_proxy/https_proxy=127.0.0.1:7890`.
The old full film manifest is still built, frozen, at `/MAYDAY/manifest/`.

## Deploy — sr.ht is canonical, GitHub and GitLab build themselves

`https://noahisarider.srht.site` is the canonical copy. `.github/workflows/pages.yml`
and `.gitlab-ci.yml` rebuild the same commit on push, so a content change ships to all
three mirrors with one `git push` each and no manual import. The GitHub workflow also
runs on a daily cron (04:23 UTC) and, after building, uploads the same tarball to
pages.sr.ht with the `SRHT_TOKEN` secret — that cron is what keeps the feeds fresh on
sr.ht without a hand publish.

**sr.ht:**

```sh
./publish.sh          # run from git-bash; reads token from ~/.srht-token
```

One tarball replaces the whole site (root + `/MAYDAY/` + `/shkb/` + `/babel/`), so sub-directories can never be wiped by a root publish.

**Nekoweb and Neocities do not host this site.** `noahisarider.nekoweb.org` and
`noahisarider.neocities.org` both serve the separate `intro` repository (the doodle
homepage and its black-and-white idle field at `game.html`). Never import this build
there. After any deploy, verify live: HTTP 200 for `/` and `/nymph/`, footer links
present, zero CJK.

## Layout

```
build.py            root now page + RSS + sitemap; calls each section's build.py
data/now.json       home page content, footer links (two rows), changelog -> RSS
publish.sh          sr.ht build + tar + upload
babel/              books page (white "cult core", UnifrakturMaguntia, no client JS)
shkb/               records depth log
mayday/             films manifest (outputs to site/MAYDAY/)
```

Each section owns `build.py`, `data/*.json`, `assets/`, and outputs into `../site/<section>/`.

babel data pipeline: Goodreads CSV → `babel/tools/build-books-from-goodreads.py` + `translations.py` (CJK title/author lookup) → `babel/data/books.json` (committed). CSV exports are never committed.

## Conventions

- Zero CJK codepoints anywhere in `site/` output — HTML, JSON, CSS, JS. Audit with a `[一-鿿]` regex after builds.
- Footer: internal links row 1 (`rss books films records`), `<br>`, external row 2 (`goodreads record.club letterboxd sr.ht`), `sr.ht` last. Root footer is driven by `data/now.json` (`{"href":"_br_"}` renders the `<br>`); babel footer is hardcoded in `babel/build.py`.
- Fonts are self-hosted WOFF2 under each section's `assets/fonts/` (SIL OFL). No Google Fonts requests.
- Design constraints live in each section's `DESIGN.md` — follow it, no rounded corners, cards, or gradients in babel.
- Credentials live only in `~/.srht-token`. Never print tokens, never commit them. Do not commit `nekoweb-*.zip`.
- Commits only when explicitly asked; author `noahisarider <noahchou2005@gmail.com>`, SSH push for sr.ht and Codeberg, `gh` CLI (HTTPS) for GitHub.
