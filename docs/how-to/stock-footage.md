# How to use stock footage from Pexels and Pixabay

The default `visuals.routes` are `stock_video`, `stock_photo`, `title_card`. Without API
keys both stock routes report "no stock provider API key is set" and every shot becomes a
title card. This guide sets up the keys and explains what is cached and recorded.

## 1. Get the keys

- Pexels: request a key on the Pexels API page
  ([Pexels API docs](https://www.pexels.com/api/documentation/)).
- Pixabay: the key is shown on the API documentation page when you are logged in
  ([Pixabay API docs](https://pixabay.com/api/docs/)).

## 2. Set them

Put them in the environment or in `.env` (never commit `.env`; `.env.example` lists the
names):

```bash
PEXELS_API_KEY=...
PIXABAY_API_KEY=...
```

`STORYFORGE_PEXELS_API_KEY` and `STORYFORGE_PIXABAY_API_KEY` also work. Check with
`uv run storyforge doctor`, which prints `set` or `not set`, never the value.

One key is enough: each route tries the providers in `visuals.stock_video_providers` and
`visuals.stock_photo_providers` in order and skips one without a key.

## 3. Choose the order

```yaml
visuals:
  routes: [stock_video, stock_photo, title_card]
  stock_video_providers: [pexels, pixabay]
  stock_photo_providers: [pexels, pixabay]
```

Pexels is first because it filters portrait results server-side. Pixabay has no portrait
filter, so the adapter keeps only files taller than wide, and its API terms forbid
"systematic mass downloads", which is why the spec ranks it second.

Coverr is in the registry but has no adapter in this version; listing `coverr` as a
provider gives "no adapter" and falls through.

## What the adapter does

For each shot:

1. Query: the line's `visual_intent` (up to 80 characters), else its three longest
   content words.
2. Search, 15 results from Pexels or 20 from Pixabay, with safe search on for Pixabay.
3. Skip clips already used in this video and videos shorter than the shot.
4. Pexels video: take the smallest MP4 at least 1080 wide, else the widest. Pixabay video:
   the widest portrait file. Photos: Pexels `large2x` or original; Pixabay
   `largeImageURL`.
5. Download, check with ffprobe, copy into `05_visuals/assets/`, and write a
   `credits.json` entry.

A rate-limited search (HTTP 429), an HTTP error or a download over `visuals.max_download_mb`
(200 MB) moves on to the next provider or route. There is no retry with backoff.

## Caching

| Cache | Location | Key | Lifetime |
|---|---|---|---|
| Search results | `<cache>/storyforge/stock-search/<sha>.json` | URL plus query parameters, excluding the `key` parameter and all headers | `visuals.search_cache_hours` (24) |
| Downloaded files | `<cache>/storyforge/stock-files/<sha[:32]><ext>` | download URL | not expired |

`<cache>` is `cas_dir` if set, else `platformdirs.user_cache_dir`. Files are copied into
the run, so each run stays self-contained. API keys never enter a cache key or file name.

## Licences

The registry entries (`config/components.yaml`) were read on 2026-12-21; both allow
commercial use. From the spec (section 9.7), check the current terms yourself:

| Provider | Notes |
|---|---|
| Pexels | Free, no attribution required; no selling unaltered copies; no depicting identifiable people in a bad light. API limits 200 requests per hour, 20,000 per month. |
| Pixabay | Free; the API forbids systematic mass downloads and many automated queries. 100 requests per 60 seconds; requests should be cached for 24 hours. |

Each `credits.json` entry stores the provider, asset id, page and download URLs, creator,
licence name and URL, `commercial_use`, the search query, the source window used, and the
file's SHA-256. `license_checked_at` is the fixed date `2026-12-21` written by the adapter
(the date the provider licences were read), not a per-download check. The YouTube
description gets a "Footage: Pexels (names)." line.

Not implemented: the spec's rule to avoid or flag clips with recognisable faces for
sensitive topics. Check the clips at `storyforge approve`, which lists every source URL.
