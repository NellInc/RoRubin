# Can RoRubin recognise support in published writing?

Protocol fixed after development and before scoring the 480 test items. This is an internal analysis of external material. Neither writer identities nor publication status nor votes go to the judge.

## Sources

* Thomas Diggelmann, Jordan Boyd-Graber, Jannis Bulian, Massimiliano Ciaramita and Markus Leippold (2020), [CLIMATE-FEVER: A Dataset for Verification of Real-World Climate Claims](https://arxiv.org/abs/2012.00614). Use the [authors' data](https://www.sustainablefinance.uzh.ch/en/research/climate-fever.html) via the [fixed Parquet release](https://huggingface.co/datasets/tdiggelm/climate_fever/resolve/ae61ccb9320a78109a246414139ff3a2bd677b8b/data/test-00000-of-00001.parquet), saved as `claims.parquet`. Pair a public claim with one Wikipedia sentence. Use that sentence's votes, never the aggregate verdict on the claim. Keep at least two nonempty votes, all identical. Use stable hash order, deduplicate normalised claim and evidence strings and take 200 supports, 100 refutations and 100 insufficient. Every fifth selection within a class goes to development. A warning is expected on either kind of non-support. This measures agreement with readers about a particular citation, not the truth of a climate claim.
* Dean Rivers, [Conundrums, Riddles and Puzzles](https://www.gutenberg.org/ebooks/52598), [plain text](https://www.gutenberg.org/cache/epub/52598/pg52598.txt), saved as `jokes.txt`. Select 96 distinct comparisons in hash order from General Conundrums. Join line wraps. Cross two riddles at a time to get two printed answers and two swaps. Use eight blocks for development and 40 for testing. The answer key tests recovery of the printed connection. A swap can be funny by accident, and a printed answer can fall flat. Only the original questions and answers are historical. The swaps are experimental.
* See [source selection](field_sources.py) for exact filters, indices and SHA-256 hashes. Climate keys are claim and evidence IDs; riddle keys index the question and answer paragraphs starting at zero after the section title. No source passages are distributed here. Prior model exposure to public texts is unknown.

## Development and decision rule

[Development scores](field-development.jsonl) cover 80 claims and 32 riddle readings. We tried both raw questions, the three-question check, a detailed question about substantive support or wordplay (`grounded` in this development file), and a further claim prompt about favouring a claim over its opposite (`alt`). We compared cutoffs from 0.10 to 0.90 by tenths. The plain positive question at 0.20 got 63 of 80 claims right. The longer alternatives peaked at 62 and 59. For riddles the detailed wordplay question got 31 of 32 at 0.50, tied with the positive raw question at 0.60. These selections use the development answers.

On the test panel compare:

1. Raw Decision 2, [original negative question](connection.py), warning at 0.50 or above.
2. Raw Decision 2, [positive question](field.py), warning below 0.50. This is the primary comparator. Also report the same responses with thresholds tuned on development (0.20 for claims, 0.60 for riddles).
3. RoRubin 0.6, three questions, original median rule.
4. [Grounded](../rorubin/connection.py), one question. Use the positive raw question for claims, flag below 0.20 and mark 0.20 to below 0.50 uncertain. Count uncertain items as unflagged. For riddles use the specific wordplay question and flag below 0.50. The claims comparison with tuned raw holds the question and cutoff fixed; neighbouring riddle prompts change.

Sixteen groups of 30 items per method. Separate all four readings of each riddle block. Rotate method order, keep exact inputs, use the first complete answer and retry only transport failures. SHA-256 of the canonical ordered method and request list: `d19f82f5e657fcdb4529e7c2e473c73dd1a8f0d9ccadda7f61a6cd909b361577`. Compare accuracy separately on claims and riddles. Report warnings per category and descriptive paired 95% percentile intervals over 10,000 resamples of whole claims or four-reading riddle blocks (seed 2704). The sample is balanced by design. Claims may share topics and Wikipedia articles. Do not pool the two tasks or infer a real editor's warning rate.

## Human check

Invite one project-affiliated reader to review eight riddles blind to original pairing, model, score and predictions. Take one reading per block, prioritising disagreements between grounded and positive raw, breaking ties by hashed key, then shuffle deterministically. Ask whether a specific connection makes the ending work, irrespective of taste. Allow unclear. Keep the ballot separate from the printed-key benchmark, exclude unclear answers from reader agreement only and publish anonymous categories only with permission. This is a check on disputed labels, not an independent panel of humour critics.

To reproduce the reading sheet, run `python -m study.field --sources DIRECTORY --ballot` with the two pinned files and DuckDB 1.4.4. Give only the resulting sheet to a reader. After recording their eight judgements, run `python -m study.field --ratings LETTERS` with the letters in order. The command calculates agreement locally and saves nothing. The book column counts agreements with the printed pairing. The other columns count agreements with each method. Keep uncertain responses in the report and out of the agreement denominator.
