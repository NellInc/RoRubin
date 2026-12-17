# Can we catch the filler without cutting the writer?

## Design fixed before the larger run

In the [earlier study](VOICE.md), one direct question about faults caught all 30 inserted platitudes. It objected to eleven published lines as well. The Watson profile spared nine of those eleven by count but missed seven platitudes. We now treat all the previous passages, including the former test set, as development data.

Three new questions ask whether the line merely announces importance or change, what would disappear on deletion, and whether a reader would still need to ask “How?” or “So what?”. We chose the questions and cutoffs after inspecting the old scores. This is a targeted repair. In the new profile, if padding reaches 0.30 and individuality is below 0.50, ask all three together. Flag padding only if the deletion check finds little to preserve (anchor below 0.35) and either stock phrasing reaches 0.80 or the hollow claim score reaches 0.90. Leave the joke check at 0.20. Count only `review` as an objection. Report `uncertain` separately.

**Test.** We selected [240 further published sentences](padding-panel.json) from 36 of Watson's essays dated before 2023. For each we wrote a single alternative intended as filler. The first 120 alternatives are generally short, the rest generally longer and more topical. The groups differ in subject as well as wording. Neither the study nor the assistant who prepared the cases can establish what Watson herself would cut. Some sentences that sound generic make useful transitions.

All 240 published targets match an older capture of the site after markup removal and whitespace normalisation. So do 70 contexts. Both versions may contain edits made after first publication. We omitted headings marked up as headings, block quotations, figures, tables and editorial notes. The assistant chose the passages and wrote the alternatives with knowledge of the method. The sampling was purposive, with up to 18 passages per piece. The new targets differ from all previous targets. Twelve appeared inside previous contexts. Exclude those twelve pairs in a sensitivity check. Only two essays (23 pairs) were absent from the earlier study. Report these separately too.

**Comparison.** Keep the earlier raw Gemini Decision 2 question about filler or forced humour at 0.25, and report 0.50 too. Reuse the first four scores for the original profile. Submit the new profile and raw question in alternating order over 16 groups of 30 cases. A sentence and its replacement always go in different requests. Both methods see the same passage and candidate, without a URL, case label, alternative or byline added. All candidates are public prose or synthetic examples.

The target is to catch every replacement raw catches at 0.25 while challenging no more published sentences than the original profile. Count newly challenged sentences as well as totals. Report false alarms, missed replacements, overlap, input tokens and elapsed submission times. For differences in accuracy, resample 36 whole essays with replacement 10,000 times (seed 2704), dividing each draw by its own number of sentences. Development results are separate. Do not adjust the measured rule on this panel.

The SHA-256 of all possible requests, with all candidates sent for the second read, is `358901ce55b8864c29c989b05c74fdae4f2561fd65cfe55bcc522aaed2be8000`. Only the candidates selected by the first pass get that read.

## Follow-up specified after the 480 cases

The frozen rule above caught 205 of the 240 replacements and challenged 28 published lines. The original profile challenged 26. We explored combinations of the scores on those 480 cases. We added a safeguard: spare the line from a padding warning if its contribution score reaches 0.35, unless the deletion check finds particularly little to preserve (anchor below 0.15). This choice was informed by the results. The separate gag check stays unchanged.

Also record a disagreement whenever the direct fault question at 0.25 flags a passage and the guarded profile does not. These are additional lines for a human editor. Including all direct objections guarantees full coverage of the direct question by construction, including its false alarms. Report both columns separately. Count only the guarded profile's own warnings as detections.

We fixed this revision before submitting [80 further pairs](padding-followup.json) from 14 of the same essays. They use short replacements because the earlier misses often involved terse statements. Twenty-five published targets had appeared within earlier contexts. Report the remaining 55 pairs separately. The test consists of eight groups of 20, with the same alternating order. The digest of the full possible requests is `d2f8c89e12014985422f63c0491a323e40f42d87172e8148c5924d8cd27d2bc3`.

## Replay

Run `python -m study.padding --check` from the checkout. It verifies file digests and recomputes the tables, disagreements and paired intervals from [development](padding-pilot.jsonl), [main](padding-larger.jsonl) and [follow-up](padding-confirm.jsonl) scores. The [response log](padding-observations.jsonl) contains request digests, ordered answer values, input token counts and submission times. It excludes the small transport checks.

For a full source replay, download the public essay pages listed in the two panels above and the [original panel](voice-panel.json), using the [filename convention](VOICE.md#reproduction). Run `python -m study.padding --check --sources DIRECTORY`. This checks author and date metadata, sentence digests, question order, selection for additional questions and every recorded response against the corresponding scores. A changed page can prevent reconstruction. The older site comparison was a separate provenance check.

The `frozen` column in the results refers to the first revision. The `watson` column is the version with the contribution safeguard. Both use identical responses. The direct comparison was submitted separately, so the cost of the default report includes all three groups of requests. No extra inference is required to change the direct cutoff.
