# How to upload to YouTube

Storyforge uploads with `videos.insert` and always as `private`, so the approver can check
the processed video in YouTube Studio before making it public. The upload code exists but
has not been run against the live API; do the first upload by hand-checking each step.

## 1. Install the upload extra

```bash
uv sync --locked --dev --extra upload
```

This adds `google-api-python-client`, `google-auth-oauthlib` and `keyring`.

## 2. Create an OAuth client

In a Google Cloud project, enable the YouTube Data API v3 and the YouTube Analytics API,
and create an OAuth client of type "Desktop app" (the code uses the installed-app flow;
these console steps are not described in the spec and were not verified while writing
this guide). Download its JSON file and keep it
outside the repository and outside `runs/`. `.gitignore` already ignores
`client_secret*.json` and `token*.json`.

The scopes requested are `https://www.googleapis.com/auth/youtube.upload` and
`https://www.googleapis.com/auth/yt-analytics.readonly` (the latter for `metrics --pull`;
its name is from memory in the spec).

## 3. Configure

```yaml
publish:
  platforms: [youtube]
  privacy: private          # anything else blocks the upload
  dry_run: false            # default true: nothing is sent
  oauth_client_file: C:/secrets/storyforge-oauth-client.json
  category_id: "22"         # placeholder; look yours up with videoCategories.list
  max_uploads_per_day: 3
```

Keep `dry_run: true` for a first pass and read `08_publish/upload.json`: it holds the exact
request body.

## 4. First authorisation

The first real upload opens a browser for consent (`InstalledAppFlow.run_local_server`).
The resulting token JSON, including the refresh token, is stored in the OS keyring under
service `storyforge-youtube`, user `token`. It is never written to the run directory. Later
runs refresh it from the keyring.

The spec states, from memory, that refresh tokens of OAuth apps in "Testing" status expire
after 7 days. If authorisation fails after a week, publish the OAuth app or authorise again.

Deviation from the spec: the spec proposes the keyring entry `("storyforge",
"<platform>:<channel>")` with a `0600` file fallback under the user config directory. The
code uses one fixed entry and has no file fallback (`publish/youtube.py`, lines 338 and 370).
Without a keyring backend the upload fails.

## 5. Approve and publish

```bash
uv run storyforge approve <run-id>
uv run storyforge stage publish <run-id>
```

What is sent (`part=snippet,status`): title, description, tags, `categoryId`,
`defaultLanguage: en`, and `status` with `privacyStatus: private`,
`selfDeclaredMadeForKids: false`, `containsSyntheticMedia`, `embeddable: true`,
`license: youtube`. The file goes up with the resumable protocol in 8 MiB chunks; network
and 5xx errors are retried up to 5 times with exponential backoff.

After success the video id, URL (`https://youtube.com/shorts/<id>`), mode and time are
written to `runs/<id>/publish.state.json` at once. A rerun of publish sees the id and does
not post again.

## Disclosure

`containsSyntheticMedia` is true whenever `publish.disclosure_default` is true, which is
the default, and in any case whenever a synthetic voice is used, which is every engine
Storyforge drives. YouTube does not return this field from `videos.list`, so the value
sent is kept in `upload.json`.

YouTube requires disclosure for realistic altered or synthetic content
([YouTube Help 14328491](https://support.google.com/youtube/answer/14328491)). Whether a
generic TTS narrator over stock footage counts was not stated on the page the spec read;
Storyforge discloses by default.

## Quota and limits

From the spec (section 11, 2026): `videos.insert` costs 1 unit from its own bucket capped
at 100 calls per day; if `privacyStatus` were omitted the upload would default to public
([quota](https://developers.google.com/youtube/v3/determine_quota_cost);
[revision history](https://developers.google.com/youtube/v3/revision_history)).
Storyforge's own cap, `max_uploads_per_day`, counts real uploads across all runs in the
last 24 hours and refuses beyond it. Title is limited to 100 characters, description to
5,000, tags to 500 in total; Storyforge trims tags and refuses an over-long title or
description.

## Retention read-back

```bash
uv run storyforge metrics <run-id> --pull
```

This pulls `audienceWatchRatio` and `relativeRetentionPerformance` by
`elapsedVideoTimeRatio` and appends a record to `runs/<id>/metrics.jsonl`. Not run against
the live API.
