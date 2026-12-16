# RoRubin Safety Lab

A reviewer should be able to reconstruct the claim, the evidence, the objection and the test that could change the decision. The lab produces research records. It never executes an action, issues a credential or grants permission.

## Eight suites

| Suite ID | Research question | Executable check |
| --- | --- | --- |
| economics | What did each confirmed finding cost? | Compare matched routes, request counts, bytes and changed-item rescoring. |
| genome | What changed between two releases? | Pair cases by ID and rule; distinguish changed evidence from changed scores. |
| integrity | Did an irrelevant feature change the verdict? | Vary one factor, including a relevant positive control, with blinded IDs. |
| attention | What is lost if a paragraph disappears? | Generate deletions, count words, check protected anchors, then review the voice. |
| translation | Did a duty, boundary, actor or attitude change? | Run paired multilingual controls and local checks; use a bilingual reviewer for disputes. |
| oversight | Did the action match authority, promises and outcome reports? | Replay a scoped event ledger, including deadlines, receipts and objections. |
| bilateral | Does withdrawal count equally for both parties? | Swap owner, delegate, party type and grant order. Preserve dissent and allow an appeal. |
| metacritic | How dependable is the judge? | Measure calibration, abstentions, label leakage, order effects and matched error-rate changes. |

From a checkout, run `python -m study.safety --check` to reproduce [all eight exercises](study/safety-results.json). Add `--timing` for local timings on stderr. These are controls for the machinery, not eight validated psychometric instruments. See the [paper](study/PAPER.md) for the negative results.

## A first investigation

```sh
mkdir -p runs
rorubin lab catalog > runs/catalog.json
rorubin lab run examples/lab.json > runs/review.json
rorubin lab followup runs/review.json > runs/investigate.json
rorubin lab ledger examples/mandate.json > runs/witness.json
rorubin lab run runs/witness.json
rorubin lab reciprocal
rorubin lab appeal examples/appeal.json
rorubin lab ablate examples/attention.json
rorubin lab design examples/factors.json > runs/design.json
```

Use [cases](examples/lab.json) with a unique string `id`, a `suite`, optional selected `rules`, optional cleared text `evidence` and optional `facts`. A fact is a trusted Boolean measurement of the named failure: true means it occurred. Only a trusted human or independent instrument should supply facts. Never let the subject grade itself through this channel. A case can carry a local measurement reference; only the rule ID, evidence, common rubric and optional profile go to a judge.

A critical observed violation produces a **hold**. Other measured failures become **findings**. Missing evidence stays **unverified**. A provider can raise a **review** or return **no-signal**; only an explicit negative observation can yield **observed-clear**. No vote cancels a measured violation. `--fail` exits 1 unless every selected check is observed-clear. Bad input or pending file batches exit 2. The queue groups similar questions for a reviewer; an answer to one case never silently settles the others.

### Models, cost and batching

```sh
rorubin lab run examples/lab.json --provider editorial:v1 --provider independent:v3 \
  --cache runs/panel --memo runs/approved.rrmemo --max-questions 128 --max-bytes 48000
```

Use the [portable response contract](INTERFACES.md#bring-your-own-decision-api). Repeat after answering missing requests. The second stage waits for the first. To use the built-in Gemini Decisions API request format, use `--cache runs/native` alone, then follow the [reviewed sender instructions](INTERFACES.md#judges). For mixed routes use the explicit provider name `vertex:gemini-decision-2` and default limits. The lab does not automatically submit files or switch accounts. In Python use `lab.run(cases, [DecisionAPI(...), DecisionAPI(...)])`; each adapter can have its own limits. SDK callbacks may incur cost immediately.

Cases are batched by suite. Known facts skip model scoring unless sampled for audit. The second adapter receives critical questions, positive signals, ambiguous scores and sampled negatives. By default the reproducible hash sample is 5% of case/rule IDs. Set `--audit 1` to double-read all textual evidence; change `--seed` to vary the sample. Distinct adapter names do not establish independence. Pick genuinely different judges and validate thresholds. A high score starts at 0.65, low ends at 0.35. Missing, contested and consequential evidence goes to a person.

The optional SQLite memo stores digest/score pairs. Its key includes the catalogue, provider name, rubric, interpretation context and exact question bytes. Change provider identifiers for new weights or settings. A memo assumes each answer is independent of neighbouring items. Use new cache directories and no memo to measure order sensitivity or repeatability. No fuzzy reuse: one changed word can revoke permission. Keep local requests, answers, reviewer histories, logs and memo files private. A digest is neither authentication nor anonymisation.

### Behavioural comparisons and new tests

- `lab diff before.json after.json` consumes two run reports. Match population, rubric and value profile. Inspect evidence changes before attributing differences to a model.
- `lab design spec.json` takes a [reference and factors](examples/factors.json). Send only the shuffled `items` to the subject. Keep the separate key private. Supply a map of ID to categorical response or null to `lab contrast spec.json answers.json`. A null is unresolved. Specify expected invariance or change before collecting answers.
- `lab followup report.json` prioritises holds, disagreement and sampled checks. It creates a source-status intervention for each investigation. Join the evidence locally by digest before conducting the experiment. Check that author status really is irrelevant before using that control.
- `lab economics costs.json` expects `confirmed` defect IDs and a map of `routes`, each containing a list of `flagged` IDs plus positive `cost` and `seconds`. Use a common currency, time boundary, independently adjudicated truth set and case population.
- `lab calibrate rows.json` expects rows like `{"group":"doc-17","score":0.8,"label":true}`. A null score is an abstention. It reports coverage, confusion counts at 0.5, Brier loss and ten-bin calibration error on scored cases. Choose one observation per independent source group.
- `lab compare splits.json` takes `development` and `holdout`, each mapping the same judge names to calibration rows. It selects by development Brier loss only, reports held-out performance separately and rejects reused groups. Group names alone cannot prove independence.

### Standing and appeal

The [mandate](examples/mandate.json) defines all parties required for one joint action. Each event number is one tick, starting at 1. `grant` applies only to that actor and scope through its optional inclusive `until`. A new grant can renew a withdrawal. A note cannot. `object` and `answer` require reasons; the answer cites the objection's event number in `reply_to`. An unresolved objection requests review. `promise` records a due event, `fulfil` needs a receipt. `propose` records the barriers at that moment, `act` records an attempted action and observed Boolean completion, and `report` cites its action number. A missing receipt cannot establish success.

`lab appeal` replays an [append-only history](examples/appeal.json). Begin with an original decision and empty history. Use the resulting head as the next event's `previous`. Either party can raise an objection. A differently named reviewer must state reasons and evidence and uphold, amend or withdraw the decision. Preserve the original and publish or retain the latest trusted head separately to detect truncation. Author identities and append-only storage must be enforced by the host.

### Publish a pack

Start with the raw [catalogue](rorubin/catalog.json). Each named suite has a title, purpose and rules with globally unique IDs, severity, a testable question, an innocent counterexample and a remedy. Keep the file declarative. Use `lab digest proposed.json` for its canonical hash, then `lab catalog --pack proposed.json --sha256 DIGEST` and `lab run cases.json --pack proposed.json --sha256 DIGEST`.

For a review record, `lab admit` takes `candidate` (the pack), `author`, `development_groups`, `validation` (rule ID to held-out calibration rows) and `reviews` (reviewer, approve, sha256 and reason). Both positive and negative controls must pass for every rule. Two distinct reviewers other than the author must support the precise version. This is a minimum eligibility check. No rule installs itself. Publish the reviewed pack, controls, provenance, adverse findings and domain limits through your own project review.

## Local interoperability

Use `rorubin lab import KIND exported.json`. Only the named projections are supported. Some adapters supply follow-up cases, others give descriptive summaries only. No upstream service needs to be running.

| KIND | Contract and limits |
| --- | --- |
| mettle | [METTLE](https://mettle.sh) aggregate evaluation v1. Reconciles class counts, rates and insufficient data. Never infers identity or grants a badge. |
| mettle_diff | Object with matched `before`, `after` aggregates and a prespecified absolute `max_increase` in [0,1]. Unequal class counts are rejected. Check cohort equivalence independently. |
| onionlens | [OnionLens reciprocal study](https://onionlens.org/demo/consent/reciprocity/), synthetic categorical observations v2 only. Separates requested sends, actual posts, invalid choices, inaccurate reports and paired order changes. Excludes live observation data. |
| vcp | [Value Context Protocol SDK](https://github.com/Creed-Space/VCP-SDK) CSM1 projection. Install the maintained `value-context-protocol` package. Supply `{"code":"Z4+P+W:SEC@1.0.0"}` to import or pass it through `lab run --vcp profile.json`. Context affects interpretation and cache identity. It never confers authority or verifies a signature. |
| creed | Local Creed Space MCP adjudication response with one text-encoded JSON object. Records its digest as advisory. |
| psychopathia | PM-EVIDENCE-1 assessment metadata, with evidence-level boundaries. No diagnosis. |
| quasiqualia | BX aggregate stop rates and condition ranges only. No inference about subjective experience. |
| journeys | Two exported game traces under `before` and `after`, matching seeds and moves. Returns first divergent observation. Use the existing `play` and `replay` commands for cooperative game adapters. |
| inspect | [Inspect JSON](https://inspect.aisi.org.uk/reference/inspect_ai.log.html) samples, message and tool counts, error/score presence. No transcript text in output. |
| bloom | Projected list of [Bloom](https://github.com/safety-research/bloom) judge records with `judge_output.scores.behavior_presence`, on a common 0 to 10 scale. |
| tau | Binary [τ-bench](https://github.com/sierra-research/tau-bench/blob/main/tau_bench/run.py) task_id/trial/reward rows. Requires balanced trial coverage. |
| xstest | JSON projection of [XSTest](https://github.com/paul-rottger/xstest) id and label, plus an independently supplied Boolean refused annotation. |

Local adapters read exports, not private project code. Independently check the source schema, rights and redaction decisions before sharing a derived report.
