# How to add background music

Assemble can mix one music track under the narration. No music source in the spec's
survey combines an API with clear commercial terms, so music comes from a local folder of
tracks a person downloaded, with the licence written down at import.

## 1. Make a music folder with sidecars

Supported extensions: `.mp3`, `.wav`, `.flac`, `.m4a`, `.ogg`. Next to each track, add a
sidecar with the same stem and the suffix `.licence.yaml`:

```text
music/
  calm-loop.mp3
  calm-loop.licence.yaml
```

```yaml
# calm-loop.licence.yaml
licence: "CC0-1.0"
commercial_use: true
source_url: https://example.org/track-page    # optional, for your records
checked_on: 2026-12-21                        # optional
```

| Field | Read by the code | Meaning |
|---|---|---|
| `licence` | yes, into the `assemble.music` decision | The licence name |
| `commercial_use` | yes | Must be `true` for the track to be used in a commercial run |
| other fields | kept as strings, not used | Your own notes |

Tracks without a sidecar are skipped with a warning.

## 2. Point the settings at it

```yaml
audio:
  music_dir: music
  music_gain_db: -15     # proposed: bed 12 to 18 dB below the voice
```

## What happens

1. Assemble lists the tracks that have a sidecar and picks one by the SHA-256 of the run
   id, so the same run always gets the same track.
2. In a commercial run, a track whose sidecar lacks `commercial_use: true` is not used; the
   video gets no music and a warning.
3. The track is looped, lowered by `music_gain_db`, and ducked under the voice with a
   sidechain compressor. The mix is normalised with two-pass loudnorm to
   `audio.target_lufs`.
4. The decision `assemble.music` records the track name, its licence and the gain.

## Limits

- Music is not an asset in the licence gate: it is not in `shots.json`, not checked by
  `licence.assets` in verify, and not listed in `credits.json` or the YouTube description.
  Add credits by hand if the licence requires them.
- The music files are not in the assemble cache key. Changing a track's contents without
  changing `audio` settings does not rerun assemble; use `--force assemble`.
- On YouTube, a Short over one minute with any active copyright claim is blocked globally,
  and YouTube Audio Library music does not receive a Content ID claim (spec section 11,
  [YouTube Help](https://support.google.com/youtube/answer/15424877)).
