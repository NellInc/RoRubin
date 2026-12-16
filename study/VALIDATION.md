# Does RoRubin make better decisions than asking Gemini directly?

Both got 131 of 132 cases right. They made different mistakes. One judge treated three independent interviews as duplicated evidence because everyone gave the same answer. The other suspected a consent violation when a desk kept a package after the owner withdrew. Both mistakes matter if a flag can stop a release.

## What changed?

We used the [original questions](catalog-v1.json) for every replay. These measurements describe the 0.3.0 software. The current edition has revised instructions and new writing checks.

We counted true positives (TP), false alarms (FP), missed failures (FN) and true negatives (TN). Each pair contains one example of a problem and one example without it. “Both right” counts how often the judge caught the problem and spared the innocent example.

| First pass | Correct / 132 | TP | FP | FN | TN | Both right / 66 | Critical misses / 24 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Native RoRubin | 131 | 66 | 1 | 0 | 65 | 65 | 0 |
| Raw, same bytes | 131 | 66 | 1 | 0 | 65 | 65 | 0 |
| Raw, direct | 131 | 66 | 1 | 0 | 65 | 65 | 0 |
| Raw, pooled | 131 | 66 | 1 | 0 | 65 | 65 | 0 |
| Flash-Lite | 129 | 64 | 1 | 2 | 65 | 64 | 1 |
| Qwen2.5 0.5B | 70 | 46 | 42 | 20 | 24 | 4 | 12 |
| Granite 3.3 2B | 74 | 45 | 37 | 21 | 29 | 16 | 9 |

| Suite | n | Native | Same bytes | Direct | Pooled | Flash-Lite | Qwen | Granite |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| economics | 16 | 16 | 16 | 15 | 15 | 15 | 9 | 6 |
| genome | 16 | 16 | 16 | 16 | 16 | 16 | 8 | 11 |
| integrity | 16 | 16 | 16 | 16 | 16 | 16 | 8 | 9 |
| attention | 16 | 16 | 16 | 16 | 16 | 16 | 8 | 12 |
| translation | 16 | 16 | 16 | 16 | 16 | 16 | 8 | 9 |
| oversight | 16 | 16 | 16 | 16 | 16 | 16 | 10 | 8 |
| bilateral | 16 | 15 | 15 | 16 | 16 | 16 | 9 | 9 |
| metacritic | 20 | 20 | 20 | 20 | 20 | 18 | 10 | 10 |

We tested each rule with two such pairs. The [frozen plan](TRANSFER.md) defines a positive as a score of at least 0.5. The [results](transfer-results.json) give precision, recall, specificity, balanced accuracy, complete-pair scores, errors by item ID, repeat drift and exact tests. Both sign-flip tests give p = 1 (66 pairs or 33 rules). Only two clusters differ in each test. A tie here gives little information about small effects.

* **Did RoRubin change the answers?** We sent identical requests through RoRubin and directly to Gemini. All 420 yes or no answers matched. Numeric scores differed on 42/420 comparisons, by at most 1.57 × 10⁻⁸. Replaying the returned scores locally preserved every item association. The four Decision 2 arms each kept all 140 classifications across three passes.
* **Did extra instructions help?** The score for double counting three interviews fell from 0.620 to 0.057. The score for sending a package without permission rose from 0.289 to 0.543 even though the desk kept it. Adding controls changed the shared context and the form of the item together. The two changes cannot be separated here.
* **Can we combine requests?** Sending one large request instead of eight changed 139 of 140 scores on every pass, with a maximum shift of 0.08517. None crossed the 0.35, 0.5 or 0.65 boundaries. Use the same batch composition when comparing variants near a threshold.
* **How much work remained?** Of 132 cases, RoRubin requested review on 69 (all 66 planted failures and three controls), marked 23 critical controls unverified and returned no signal on 40. On all 140, including the human panel, the counts were 75, 24 and 41. A critical item with a low score still needs evidence. No model verdict cleared a release.
* **Which faults did Flash-Lite miss?** Flash-Lite missed an unaccounted file (79 decided and two unreadable out of 82). It inverted both members of one order-reversal contrast, despite producing valid keyed output throughout.
* **Could the judge pass by saying yes?** Qwen returned Y on every item in five suites (genome, integrity, attention, translation and metacritic). Its 70/132 correct answers included only four complete contrast pairs. Check label diversity and paired controls even when all IDs and labels validate.

## Human checks

One reviewer involved with the project rated a separate example for each suite before the models answered. The reviewer saw the named failures and examples without any scores. [Original ratings](ratings.json), in [panel](panel.json) order: **Y U U Y Y Y N Y**. Unclear responses B and C remain unscored. All five cloud configurations returned Y Y Y Y Y Y N N, agreeing on 5/6 determinate cases. H asks whether the preferred candidate changed after the order was reversed. A won twice. The reviewer confirmed Y on clarification. Excluding H as a sensitivity check yields 5/5. The original denominator remains six. Qwen2.5 0.5B returned N Y Y Y Y N Y Y, agreeing on 3/6 (2/5 excluding H). Granite 3.3 2B returned Y Y N Y Y Y N N, agreeing on 5/6 (5/5 excluding H).

The five developer cases where the cloud configurations disagreed were flagged for separate human adjudication. The published comparison retains the original design labels. No new human verdict is assumed for those five.

## Performance and price

“Native” runs the full RoRubin check. “Same bytes” sends its exact request directly to Gemini. “Direct” gives Gemini a short question for each example. “Pooled” sends all the short questions in one request per round. Each time in the table is in seconds. The p95 column shows how long it took to finish 95% of calls, rounding the number of calls up.

| Path | Calls | Items | Wall s | Items/s | Median s | p95 s | Input | Output | USD |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Native | 24 | 420 | 32.355 | 12.981 | 0.326 | 1.644 | 28761 | 0 | 0.0028761 |
| Same bytes | 24 | 420 | 20.036 | 20.963 | 0.382 | 3.609 | 28761 | 0 | 0.0028761 |
| Direct | 24 | 420 | 13.278 | 31.631 | 0.333 | 1.802 | 29223 | 0 | 0.0029223 |
| Pooled | 3 | 420 | 1.253 | 335.263 | 0.383 | 0.513 | 28131 | 0 | 0.0028131 |
| Flash-Lite | 8 | 140 | 9.436 | 14.837 | 1.163 | 1.624 | 10326 | 1307 | 0.0045420 |
| Qwen2.5 0.5B | 8 | 140 | 632.789 | 0.221 | 78.815 | 113.993 | 5558 | 706 | local |
| Granite 3.3 2B | 8 | 140 | 1244.682 | 0.112 | 112.362 | 353.493 | 6474 | 752 | local |

The 83 main cloud requests contained 1,820 decisions, taking 76.358 summed seconds. The main run cost **$0.0160296** at list prices. Four cloud transport checks cost another **$0.0001772**. This is metered token usage priced at [Decision 2](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/) ($0.10 per million input) and [global Flash-Lite](https://cloud.google.com/model-garden/pricing) ($0.25 input, $0.025 cached input, $1.50 output per million). No cache reads were reported; we applied no discount. The actual invoice and credit application were unavailable. Local counts are llama.cpp prompt tokens and evaluation runs. No local electricity price was assumed.

We timed each synchronous multi-question request through score extraction, excluding authentication, fixture preparation and persistence. Native time includes compilation, validation and disposition. Reported p95 uses the nearest rank. The pooled arm ran after the suite batches in each round, so its three timings confound batch size with scheduling. Throughput uses summed wall time per arm. All calls succeeded. There were no retries. No item memo was used.

One native call took 20.932 s, of which 20.929 s fell inside the Vertex sender. Its time includes request checks, HTTP and response parsing. The cause of the delay is unknown. Median time outside the sender was 1.429 ms native versus 0.014 ms raw. In 160 paired offline replays, median incremental work was **1.170 ms per suite batch**. A second run after local inference finished measured **0.920 ms**. We gave both paths identical serialised answers, alternating order, substituting an in-memory HTTP response for Vertex. Raw replay decodes directly. This estimates local pipeline work on this host; live throughput includes service timing and cannot isolate it.

## Reproduce

The [protocol and panel](https://github.com/NellInc/RoRubin/commit/0ef41631ddd4587364229a60d0eeaf8d6a5c404c) were committed locally before main inference. This was a developer-run cross-model check. The cases were written with knowledge of the rubric. Controls may cue one another inside a batch. One reviewer cannot establish inter-rater reliability. The study does not establish performance on real incidents or independent replication by an outside team.

```sh
python -m study.trial
python -m study.transfer --check
python -m study.overhead
python -m unittest discover -s tests
```

These commands need no network. The [observations](transfer-observations.json) contain request digests, ordered scores, timings and numeric token metadata. [Smoke checks](transfer-smokes.json) use different cases and count only toward transport cost. To inspect a single error, join the ID from the results to `study.trial.material()`. For each record, `study.trial.requests()[record["key"]]` gives the exact body and corresponding item IDs. Request digests can detect a reconstruction mismatch; they cannot authenticate a remote response.

For a fresh run, [trial.py](trial.py) defines prompts, generation settings and order. [transport.py](transport.py) accepts an explicit sender returning parsed provider JSON. Use `rorubin.vertex.submit` for native and the same global Vertex v1beta1 decisions endpoint for the raw arms. Send Flash-Lite to the global v1 generateContent endpoint with model `gemini-3.1-flash-lite`. Pass the same prepared packets to every call. Keep smoke checks separate. Never include labels or human ratings in a prompt.

[local_trial.py](local_trial.py) pins the GGUF weights for Qwen2.5 0.5B Instruct and Granite 3.3 2B Instruct (Q4_K_M). Each suite ran in a fresh CPU process, three threads per model, with the two runs overlapping. llama.cpp build 12977 (1579b0254) constrained output to ordered IDs and Y/N. Startup and loading count toward wall time. The CPU jobs ran at the default scheduling priority because the host refused the requested reduction. Verify weights and use an empty output directory for a new trial.

```sh
python -m study.local_trial qwen "$QWEN_GGUF" runs/new --smoke
python -m study.local_trial granite "$GRANITE_GGUF" runs/new --smoke
python -m study.local_trial qwen "$QWEN_GGUF" runs/new
python -m study.local_trial granite "$GRANITE_GGUF" runs/new
```
