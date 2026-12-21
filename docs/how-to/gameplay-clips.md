# How to use free-to-use gameplay clips

The `gameplay` route uses local gameplay recordings as the moving layer under the
narration, like the two reference videos in the original request. "Free to use" is the
uploader's own label, not a standard licence, and the footage shows a third-party game. The
component `gameplay-clips` is therefore registered with licence `uploader-label`,
`commercial_use: false` and `verified_on: null`, and the licence gate refuses it in every
commercial run.

## 1. Collect clips with a sidecar each

Put clips (`.mp4`, `.mov`, `.mkv` or `.webm`) in one folder. Next to each clip, add a
sidecar with the same stem and the suffix `.licence.yaml`:

```text
clips/
  surf-01.mp4
  surf-01.licence.yaml
  parkour-02.mp4
  parkour-02.licence.yaml
```

```yaml
# surf-01.licence.yaml
source_url: https://www.youtube.com/watch?v=...
uploader_terms: "Text of the uploader's terms, copied when you checked them."
checked_on: 2026-12-21
```

| Field | Meaning |
|---|---|
| `source_url` | Where you got the clip |
| `uploader_terms` | What the uploader says you may do, in their words |
| `checked_on` | When you read those terms |

Clips without a sidecar are ignored. The code does not validate the fields; it copies them
into `credits.json` as `source_page_url`, `license_note` and `license_checked_at`. Also read
the game publisher's rules for gameplay footage; the spec notes that was not done for the
reference videos.

## 2. Enable the route

```yaml
commercial: false
visuals:
  gameplay_dir: clips
  routes: [gameplay, title_card]
```

Put `gameplay` before or after the stock routes depending on what you want as the default.

## How a clip is chosen

For each shot, the clip and the window start are chosen from the SHA-256 of
`<run id>:<shot id>`, so the choice looks random but is reproducible and recorded. A clip
shorter than the shot is skipped. The window offset lies in `[0, duration - shot - 1 s]`.
The clip is copied into `05_visuals/assets/gameplay-<name>`, and `credits.json` records the
source URL, the uploader terms, the check date, `commercial_use: false` and the `in_s` and
`out_s` of the window. Assemble cover-fits the clip to 1080x1920.

## Limits

- Gameplay has no relation to the script. It conflicts with the coherence and segmenting
  rules in the principles library, and the same clip under many videos is the repetition
  that platform originality policies describe (spec sections 9.6a and 11).
- The spec suggests capping reuse per clip in the variation budget. This is not
  implemented: the variation budget covers style, arc, template and hook archetype only.
- Each shot picks its clip independently, so one video can cut between clips.
