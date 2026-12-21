# Why Storyforge exists

## The observation

The project started from an observation about how people use social media: short-form
videos with little depth (a narrated fact, a familiar story shape, captions, some moving
background footage) hold attention well enough to circulate widely on TikTok, YouTube
Shorts and Instagram Reels. The earlier version of this repository, a Reddit-to-video
script, set out to show that such content is surprisingly simple to produce automatically:
take a post, read it aloud with a synthetic voice, put it over footage, and the result
looks like much of what these feeds already carry.

That is an observation, not a measured result. The project does not claim that this kind
of content retains attention better than other kinds; see
[what the evidence supports](evidence.md).

## What changed

Storyforge replaces that script; none of its code is reused. Instead of hiding the recipe,
Storyforge writes it down. Every run picks, and records in `manifest.json`:

- an ideation mode (explore, combine, transform) and the idea chosen from a scored pool;
- a narrative template, an emotional arc, a tension mode and a style card;
- a hook, a hook question and a payoff sentence;
- the result of every rule in the principles library, each labelled as a study finding
  (F), a proposed default (P) or practitioner lore (L).

Thresholds are configuration values, marked "proposed" where nothing backs them. Rules
that only describe a script never gate it or predict its popularity.

## Why make the formula explicit

There are three reasons, and they pull in the same direction.

1. **Measurement.** A declared structure can be checked and varied, and retention data
   from published videos can later be joined to it through `metrics.jsonl`. The literature
   reviewed for the spec contains no peer-reviewed test of hook wording, cut rate or
   captions against short-form retention, so the only way to learn whether the formula
   works is to log it.
2. **Labelling.** Writing each rule down with its source and label shows how much of the
   common advice for short videos is lore. Most of the "rules" a tool like this follows are
   proposed defaults or practitioner claims, not findings.
3. **Critique.** If a pipeline of a few hundred lines can produce a plausible short from a
   topic, that says something about the format. Making each step visible, with the reasons
   and the weak evidence beside it, is a way of examining the format rather than only
   exploiting it.

## Constraints the project sets itself

- A human approves every video, and the approval is bound to the SHA-256 of the exact file.
- Synthetic voice is always disclosed; YouTube gets the flag by API, TikTok and Instagram
  get a manual checklist step.
- The payoff must answer the hook. Rules in `principles/ethics.yaml` (all P) say not to
  optimise for loops or cliffhangers that add no information, not to use negativity as a
  click lever beyond what the content warrants, and not to present the narrator as a human
  expert.
- A variation budget and a similarity check work against producing the same video
  repeatedly, which is also what platform originality policies penalise.
- Licences are checked by a gate, and commercial use is refused for anything not cleared.

The spec cites a meta-analysis of 71 studies that found short-form video use correlated
with poorer attention (r = -.38) and inhibitory control (r = -.41)
([Psychological Bulletin 151(9), 2025](https://ifp.nyu.edu/2025/journal-article-abstracts/bul0000498/)),
and a magazine critique noting that the design cannot show causation
([Reason, 31 December 2025](https://reason.com/2025/12/31/study-short-form-video-isnt-rotting-your-brain)).
The project does not resolve that question. It is one reason the ethics rules exist.

## What Storyforge is not

- Not a growth tool. Nothing in it predicts views.
- Not evidence that the formula works. It is a way to collect that evidence.
- Not a web service. It is a single-machine CLI.
