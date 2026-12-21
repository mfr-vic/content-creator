# What the evidence does and does not support

The principles library (`principles/*.yaml`) encodes storytelling, creativity and
multimedia rules. This page explains how much weight each kind of rule can carry. The
sources and wording follow section 8 of the specification; citations marked "from memory"
there were not reopened when the spec was written.

## Labels

| Label | Meaning | What it allows |
|---|---|---|
| F | A study finding | May be cited as evidence, within the study's population and measure |
| P | A proposed default written for this project | A starting value to keep in configuration and calibrate |
| L | Practitioner lore | Treat as a hypothesis; never as proven |
| F/P | The underlying finding is F; the check or threshold Storyforge applies is P | The definition is evidence; the check is not |

No P or L rule may be described as proven, in code, prompts, generated text or these docs.

## Three findings that limit every claim

1. **Arc shape did not predict popularity.** Boyd, Blackburn and Pennebaker found no
   meaningful link between narrative arc shape and ratings for romance novels or films,
   and concluded that structure was unrelated to how much audiences liked a story
   ([Boyd et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7413736/)).
2. **Theory-coded features barely predicted TikTok success.** A study coding about 10,000
   TikTok videos on 77 theory-driven variables found most variables unrelated to platform
   success and only modest gains over an account-size baseline
   ([arXiv:2606.16053](https://arxiv.org/abs/2606.16053)).
3. **No experiment on short-form retention was found.** No peer-reviewed experiment was
   found that tests hook wording, cut rate, caption presence or duration against retention
   on TikTok, Reels or Shorts.

So the arcs, templates and hooks are planning parameters and descriptive checks. They give
each video a declared structure that can be verified and varied. They do not predict views.

## What descriptive data shows

The opening is where viewers leave. In one Finnish advertiser's TikTok ads, about 85% of
viewers who started were gone before the 25% mark
([Salminen et al. 2024](https://jyx.jyu.fi/bitstreams/e568795f-bef8-4663-bc9d-444feb27a09a/download)).
In data donated by 347 TikTok users, about 45% of views were watched to the end and 40%
were skipped before halfway
([Zannettou et al. 2024](https://pure.mpg.de/rest/items/item_3594318_1/component/file_3594319/content)).
Both are small or single-source samples. They support caring about the first seconds; they
do not show which openings work. `hook.first_3_seconds` is therefore labelled L.

## Hooks and payoff

Curiosity in Kang and colleagues' trivia experiments was an inverted U against confidence,
peaking near 50%, in three small samples of 19, 16 and 30 people
([Kang et al. 2009](https://www.cmu.edu/dietrich/sds/docs/loewenstein/WickCandleLearning.pdf)).
On the Upworthy archive, a preliminary working paper found higher clicks with
forward-reference language, numbers and concreteness, and lower clicks with questions and
direct address, at roughly 3% relative per standard deviation
([Banerjee & Urminsky 2021](https://home.uchicago.edu/ourminsky/Banerjee_Urminsky_Headlines.pdf)).
These are trivia and headline results, used as weak priors. Every hook rule is P, and the
0.2 to 0.7 "partial knowledge" band should be calibrated on human ratings because LLM
judges are overconfident.

Open loops are not justified by memory: a 2025 meta-analysis found no general memory
advantage for unfinished tasks, though the tendency to resume interrupted tasks was
supported
([Ghibellini & Meier 2025](https://ideas.repec.org/a/pal/palcom/v12y2025i1d10.1057_s41599-025-05000-w.html)).
`hook.no_zeigarnik_claim` (F) records this.

## Emotional arcs

Reagan and colleagues found six arc shapes in 1,327 Project Gutenberg novels using
10,000-word windows
([Reagan et al. 2016](https://epjdatascience.springeropen.com/articles/10.1140/epjds/s13688-016-0093-1)).
The same group found dictionary sentiment unreliable on short text, the best dictionary
reaching F1 0.44 on single sentences
([arXiv:1512.00531](https://ar5iv.labs.arxiv.org/html/1512.00531)). The finding concerns
novels. A 60 to 150 word script is a very different object, so the arc match rules are P
and warn only.

## Multimedia rules

Mayer's chapter gives median effect sizes from laboratory learning studies (coherence
d = 0.86, signaling d = 0.70, redundancy d = 0.10, temporal contiguity d = 1.31, segmenting
d = 0.67, personalization d = 1.00, human over machine voice d = 0.74)
([Mayer](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf)).
They come from instructional lessons measured by tests, mostly with students, not from
entertainment video or watch time. The rules built on them are F/P. A subtitle experiment
with 125 non-native speakers found essentially no effect of subtitles on test scores
([van der Zee et al.](https://econtent.hogrefe.com/doi/10.1027/1864-1105/a000208)), so
caption benefits for retention remain lore (`mm.captions_lore`, L). The human-over-machine
voice result predates modern neural TTS (`mm.voice_open`).

## Creativity scores

Semantic distance and human creativity ratings correlated only about .52 to .55 in one
comparison of chatbots and people
([Koivisto & Grassini 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10502005/)), so the
automatic novelty score is not creativity. Access to GPT-4 ideas raised story novelty by
8.1% and usefulness by 9.0% in a preregistered experiment, and made the stories more
similar to each other
([Doshi & Hauser 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11244532)). Storyforge keeps
novelty and usefulness as two numbers for that reason (`create.two_scores`, P).

In this implementation the novelty embedder is a dependency-free hashing bag of words
(`hashing-bow-512`). It catches near-duplicates; it has not been validated against human
ratings at all.

## Lore and experiments

"A cut every 2 to 3 seconds", "burned-in captions raise retention" and "ideal length is 21
to 34 seconds" were found only as practitioner claims. The spec recommends encoding them as
experiment variables. `principles/experiments/caption-mode.yaml` is one such pre-registered
comparison (status `draft`): engage against signal captions, 3-second hold rate on YouTube
Shorts, at least 20 videos per variant, a permutation test.

## How the implementation narrows this further

- Arc checks never gate scripts under 150 words and never feed a popularity prediction
  (`arc.never_gate`, F).
- LIWC, spaCy, VADER and NRC-VAD are not used. Word-list rates come from small closed lists
  in `principles/lexicons/` that approximate LIWC categories. Every number computed from
  them is indicative.
- An LLM judge measures agreement with a rubric, not quality or retention.

The only ground truth the project accepts is retention data from published videos. After a
few dozen videos, `metrics.jsonl` joined to the manifests would be the first dataset the
spec found that tests these rules on short-form video.
