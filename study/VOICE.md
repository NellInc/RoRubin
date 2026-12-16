# Watson essay profile

This plan was fixed after development and before submitting the test and additional published passages. Only the model responses are held out: the same assistant chose the passages, wrote the alternatives and built the checks. No claim of independent human adjudication follows from publication.

## What the examples represent

The [essay index](https://www.nellwatson.com/essays/) listed 72 items with years before 2023. We selected 45 essays attributed to Nell Watson with matching historical sentences. The [manifest](voice-panel.json) links paths under `https://www.nellwatson.com`, current publication dates and earlier site metadata. Ten dates differ between editions; all precede 2023. We used prose paragraphs outside quotations marked as blockquotes, figures, tables, editorial notes and site furniture. This is a purposive sample. We left out fiction, several specialist subjects and pieces without a suitable match.

Each case supplies up to two preceding sentences or a preceding paragraph and asks about one subsequent sentence. Every published target was present in both the public page and a local capture of the earlier site, after stripping markup and normalising whitespace. The older capture can itself contain later edits. We cannot establish the exact wording on the first publication date. Of 60 contexts, 31 matched the earlier site too. The rest are from the current edition. Only material available on the public site was sent to the model.

The manifest stores digests of the context and target and the two replacement lines written for this experiment. The alternatives are **generated examples, never quotations from Watson**. One is intended as polished filler, the other as a detachable gag. A reader may prefer either one. Publication is a positive example of a past editorial choice. We have no record of a decision to cut either replacement.

## Design

Take every third essay, starting with the first in manifest order, for calibration (15 essays). Test the other 30, giving 90 decisions per method. No essay contributes to both groups. A separate check uses 15 more published lines from the test essays, selected before inference to include figurative language, blunt statements and apparently generic conclusions. These cases do not enter the main comparison. Each request contains fifteen distinct essays. Siblings are in different requests. Alternate which method goes first. Neither receives the author's name, dates, other alternatives, ratings or the expected verdict. A name that occurs in the published prose itself remains visible.

The primary comparison is [the Watson profile](../rorubin/voice.py) against [one calibrated direct question](voice.py) on Gemini Decision 2. Both see identical contexts and candidate lines. Report the direct question at 0.50 too. For the direct question search 0.05 to 0.95 in steps of 0.05, giving a published sentence twice the weight of each replacement. Break ties in favour of keeping published lines, then the value closest to 0.50 and finally the lower cutoff. The resulting direct cutoff is 0.10. A score below it triggers review.

We explored four readings: contribution, generic padding, gratuitous humour and individuality. Report their equal average after reversing negative scores, and a weighted average with weights proportional to positive differences in mean quality between published and replacement lines. Calibrate the cutoffs as for the direct question. Also compare separate padding and gag warnings at 0.50. The selected profile fits the two warning thresholds independently on published lines against the corresponding alternative. Use the same grid and tie rules, again counting each published line twice. Trigger review if padding reaches 0.75 or the gag score reaches 0.20. The other readings supply counterevidence. Scores are model dependent and do not estimate authorship.

Report the number of each kind flagged, correct decisions, balanced accuracy (average of published retention and replacement detection), and differences in ordinary accuracy using 10,000 paired bootstrap samples of whole essays (seed 2704). For the additional passages report objections only. Record questions, input tokens and elapsed submission time. Use the first complete response for each batch. A separate invitation to judge twelve endings covers a handpicked subset, with no model verdicts shown. A reader can recognise their own prose. Keep any permitted ratings separate from calibration and the main result.

## Reproduction

Run `python -m study.voice --check` for offline scoring. For complete replay, save the public pages named in the manifest under a directory, replacing each path's interior slashes with underscores and dropping outer slashes. For example, save `/blog/2014/2/4/courage/` as `blog_2014_2_4_courage.html`. Add `--sources DIRECTORY` to check bylines, publication dates, original text digests, request order and score mapping. It stops if the public text changes. No private site checkout is required. Matching the older capture was a separate provenance check.

Ordered request SHA-256:

* Calibration: `501272b14bf28b6e9faf34c9798a249f0394f2cdce0f8b89278d2bf39878e431`
* Test: `4ecb1c7ebb203c9f1d58d14e968c0ba99a024e0fcf8018c526c7235f9297d842`
* Additional published passages: `2f9708564a7d2ac79ef2b0c85c84f6e47d798a7a05a5a09748b6346094966147`

### Additional raw question after the main analysis

The calibrated direct question missed every inserted gag on the test set. To check whether the baseline was unusually weak, we added one further direct question after seeing the results. It names the two faults and asks whether either is present. Keep the source panels, grouping, shared instruction and Watson profile unchanged. Score the negative judgement at 0.50 or above and at a threshold fitted on development with the same double weight for published endings, grid and tie rules. Report this comparison separately. It is exploratory.
