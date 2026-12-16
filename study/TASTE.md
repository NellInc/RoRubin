# Which drafts would readers keep?

Protocol written after development, before collecting the test and desk answers. The primary comparison is against a single direct Gemini Decision 2 question with its cutoff chosen on separate development examples. Retain the unadjusted 0.50 baseline as well.

## Material

* Nabil Hossain, John Krumm, Michael Gamon and Henry Kautz (2020), [SemEval-2020 Task 7: Assessing Humor in Edited News Headlines](https://cs.rochester.edu/u/nhossain/humicroedit.html). Save the [complete task archive](https://cs.rochester.edu/u/nhossain/semeval-2020-task-7-dataset.zip) as `humor.zip`. From subtask 2 take two edits of the same headline. One has a mean reader grade at most 0.6 out of 3, the other at least 1.4. Supply the original headline as context. Use 80 pairs from dev for development, 200 from test for evaluation.
* Alexander Fabbri and colleagues, [SummEval](https://github.com/Yale-LILY/SummEval#human-annotations). Save the [authors' annotations](https://storage.googleapis.com/sfr-summarization-repo-research/model_annotations.aligned.jsonl) as `summaries.jsonl`. Pair two generated summaries of the same news story. Add the three experts' scores for coherence, relevance and fluency. A weak summary has at most 30 of 45, a stronger one at least 39. Use the first human reference as context. We have no full article in this test and omit factual consistency. Use 24 stories for development and 64 others for testing.
* [Selection code and archive digests](taste_sources.py). Pick by hash order within the grade bands. Exclude repeated normalised strings across sources, splits and candidates. No URLs or email addresses. The models see the context, draft and genre only. Competing drafts go in different batches. Retain tokenisation as supplied. These are public examples and may occur in pretraining. The pairs are deliberately separated in quality. Human grades provide proxies for editorial taste, with no claim that the judges were deciding whether to publish or that they labelled forced jokes.

## Methods

Compare [the direct questions](taste.py) with [three specific questions](../rorubin/taste.py). We tested [two sets of prompts](taste-development-prompts.json) and combinations of their [development scores](taste-development.jsonl), exploring thresholds from 0.05 through 0.95 by 0.05. For each genre choose the raw threshold that maximises correct classifications, breaking ties by distance from 0.50 and then the smaller value. Raw flags below 0.15 for headlines and 0.50 for summaries.

For humour, average predicted reader amusement and ease of picturing the surprise. Report a forced-joke objection separately at 0.50 or above. A forced delivery and a weak punchline can come apart. For prose average standalone clarity, preservation of the point and one minus the patchwork score. Each mode flags a mean below 0.50. Show individual objections and conflicts even for a draft that clears the bar. An unflagged draft has no guarantee of quality.

Rotate the order of two methods over 16 groups of 33 drafts. Use the first complete answer; resume only for failed transport. Frozen ordered request digest: `4f2630c18ee9ba60d96df4d08464bf9d38b5cb13e79f5ace4895b0fcda76c68c`. Report weak drafts flagged, stronger drafts flagged, total correct and how often the higher score goes to the better-rated draft. Count ties as unsuccessful rankings. Report accuracy differences in percentage points with descriptive 95% intervals from 10,000 bootstrap resamples of whole pairs, seed 2704. Keep genres separate. Report measured input tokens and summed request durations. Development and smoke calls are outside those meters.

## Desk check

The assistant also wrote [12 short examples](taste-desk.json) for a separate blind read. The brief precedes each passage. One project-associated reader is invited to keep, return or abstain on each draft without seeing model output. Keep all cases, exclude abstentions from agreement and publish only permitted ratings. Apply the same prompts and cutoffs without fitting to the reader. The desk examples are outside the headline and news-summary formats. Request digest: `f8c7cb91f291c9b1ee4fba1ad74a4153d036d4e8267d2c6a9d6f6bb39fbef503`.

For another blind reading, show only the brief and text of each desk example, in order. Ask whether the reader would keep the line as written (K), cut or send it back (C), or is unsure (U). Run `python -m study.taste --ratings LETTERS` after recording the twelve letters. This comparison runs locally and writes nothing.
