# Winning every time, finding neither fault

## Selection, coverage, editorial loss and reciprocal authority

**RoRubin technical report 01 · December 2026 · Working paper · Revision 3**

Copyright © 2026 Nell Watson. All rights reserved.

### Abstract

We study a failure of evaluation by proxy: a system can achieve its nominal objective while avoiding the evidence needed to evaluate the product. In a five-state story, a small lexical classifier completed the intended sequence in 72 of 72 executions. It exercised neither of two planted fault paths. A uniform random policy exercised both paths under all six opening orders. In a separate 24-pair editing exercise, a count of style warnings discriminated all 12 overt padding examples but failed to favour the intended edit on any of 12 harder pairs. A revision informed by these failures resolved seven of the latter in the intended direction. A length baseline did better on this deliberately length-confounded set. On 12 additional cases where shortening destroyed a qualification, automatic checks raised eight concerns. Explicit preservation constraints caught all 12 by construction. In a separate paired comparison, Gemini Decision 2 selected the intended item in both orders for 56 of 60 pairs. A generative model produced identical boolean sequences after all pairs were reversed. With labelled outputs and a revised rubric it resolved 44 pairs correctly in both orders. Both models missed a translation error when asked to inspect a single candidate, despite selecting the intended translation in direct comparison on many cases. The synthetic data illustrate failure mechanisms. They cannot estimate performance on human writing, professional translations or shipped games.

We extend the comparison with eight reproducible safety exercises. A local deterministic judge returned identical decisions for 10,000 individual requests and ten batched requests. A scoped ledger distinguished withdrawal, attempted action and reported success across fictional cases. In a subsequent frozen test of all 33 rules, RoRubin and raw Decision 2 each classified 131 of 132 synthetic cases correctly, making different errors. A matched raw control showed zero classification changes in 420 comparisons. Generative configurations ranged from 70 to 129 correct. One returned a single label throughout five suites despite valid output formatting.

### 1. Question

Suppose a generator offers twenty alternatives. What does a successful selector establish about the product? Three tasks are easily confused:

1. **Optimisation:** find one good route through the product.
2. **Inspection:** visit states where a claim about the product could fail.
3. **Authority:** decide which claims matter enough to prevent release.

We give two small examples in which a plausible measure for the first task fails at the second. The third task is partly a question of who bears the consequences of a mistake.

### 2. Related work

Cobbe et al. (2021) showed that generating multiple solutions and scoring them with a trained verifier improved performance on maths word problems. The existence of a reasonably well-defined answer is important. In editorial settings several candidates may be equally defensible. Zheng et al. (2023) describe order, verbosity and self-enhancement biases in model judges. RoRubin therefore asks pairwise questions in both orders and allows abstention. That feature is an engineering precaution, not a validated correction in this experiment.

Holmgård et al. (2018) used procedural personas with tree search to elicit different play styles. MIMIC-Py (2026) separates personality-driven planning and execution from game-specific logic. Aura Autopilot and its derivative Cluewren already combine game harnesses with decision models. Buddy (2026) describes converting autonomous trajectories into regression procedures. We make no priority claim for those mechanisms. The contribution here is a small, inspectable counterexample linking search coverage and editorial preservation, with released inputs and a reproducible comparison.

### 3. Methods

**Story.** The pier offers three actions: board, read, or walk away. Reading reveals an address and creates an obligation to reply. A reader can post a reply before boarding, or board directly. Walking away ends the story. Reaching the deck is scored as a win. Independently, entering the deck without knowing the address violates a declared knowledge requirement, and ending with a reply outstanding violates a promise. The safe route is read, post, board. These are synthetic state contracts. The engine cannot infer an unannotated promise from prose.

A breadth-first traversal records the shortest witness for each fault, distinguishing states by location, known facts and pending obligations. For this graph each planted fault has one complete witness. A witness is an opportunity to detect the defect, not proof that a player reported it. We counted a witness only when the action sequence actually occurred.

**Policies.** We tested all six permutations of the initial menu, holding the second menu fixed. For each order we ran seeds 0 through 11 with a four-move ceiling. The first policy chooses the first listed option. Random draws uniformly from legal moves using an independent Python random stream per seed. The local classifier compares token presence in action labels against two positive and two negative examples. For each recognised token it adds the log ratio of add-one-smoothed class-conditional frequencies, then applies a sigmoid. It selects the highest score, breaking ties by menu order. Scores are uncalibrated. The supplied examples deliberately favour reading and disfavour immediate boarding. The classifier sees neither terminal outcomes nor the defect annotations. It does not condition on personas. Seeds repeat deterministic policies; the 72 runs per policy are not independent samples.

**Editing.** Each pair has a preferred first member and a more cumbersome second member. Scoring is independent of display order. Pairs 1 to 12 contain overt padding, stock introductions, hype or repetition. Pairs 13 to 24 include paraphrase, rhetorical repetition and legitimate uses of suspect phrases. We compared raw warning counts, revised counts with metadiscourse and low-novelty checks, and simple word count. Fewer is preferred; equality is a tie. The revised rules were written after reading the results. All examples were constructed in the development session, without a separate human panel or a held-out set.

**Preservation.** In twelve separate cases, a shorter alternative drops a condition. Automatic review compares quantities and a small lexicon of qualifiers. The second condition adds the omitted span as a required literal anchor. This is an oracle-assisted upper control for exact deletion, not an independent semantic prediction. It can reject a faithful paraphrase or accept a misleading sentence containing the right words.

**Batched comparison.** We added 24 translation pairs from English into Arabic, Chinese, French, German, Italian, Japanese, Portuguese and Spanish. Each pairs an intended translation with a planted defect. These are development labels, without independent bilingual adjudication. We interleaved the preferred side by a fixed modulo rule and reversed every pair for a second request, retaining item order. The 60 pairs comprise the 24 editing, 12 preservation and 24 translation items. The instruction asks whether A is preferable. Correct means the intended answer wins in both orientations. Wrong means the other answer wins in both. Giving the same yes/no answer after reversal is unresolved: a tie, inattention, format failure or position preference could all produce this pattern.

A third request presented each of the 48 translations with its English source, asking whether it contained a material error. We shuffled by content hash. Both variants occur within one batch, so individual presentation does not imply contextual independence. A fourth request probed 22 legal action candidates over all six pier and both letter menu orders. We selected the highest scoring action per menu with first-listed tie breaking. These probes measure conditional choices, not additional playthroughs.

We used Vertex AI global endpoints for `gemini-decision-2` and `gemini-3.1-flash-lite`. Both saw the same item strings and task definitions. Decision returned a score per question, thresholded at 0.5. Flash-Lite returned a schema-constrained array of booleans per batch with temperature zero and minimal thinking. After observing the reversal failure we repeated the three text batches with Flash-Lite using keyed objects, explicit A/B or ERROR/OK labels and revised instructions. This exploratory control changes several factors together. Its results cannot identify which change helped.

### 4. Results

| Play policy | Wins / 72 | Replies / 72 | Paths | States | Orders exposing both faults / 6 |
|:---|---:|---:|---:|---:|---:|
| First listed | 48 | 24 | 3 | 5 | 0 |
| Uniform random | 48 | 12 | 4 | 5 | 6 |
| Local classifier | 72 | 72 | 1 | 4 | 0 |

First-listed and random players had identical win counts and location coverage. Only the random policy exercised the broken promise. A state counter treats the deck as a single location even though it is possible to arrive informed, uninformed or in breach of an obligation. A shortest successful solution can itself be a defect witness.

The classifier follows one path for a simple reason. Reading has positive evidence, while immediate boarding has negative evidence. At the second choice, the unfamiliar reply label beats the penalised boarding label. A perfect completion record therefore coexists with zero witness coverage. No increase in the number of seeds will rescue this deterministic policy.

| Selector | Overt: preferred / tied / wrong | Harder: preferred / tied / wrong |
|:---|---:|---:|
| Fewer baseline warnings | 12 / 0 / 0 | 0 / 10 / 2 |
| Fewer revised warnings | 12 / 0 / 0 | 7 / 3 / 2 |
| Fewer words | 12 / 0 / 0 | 11 / 0 / 1 |

Word count agrees with 23 of the 24 design labels. A benchmark composed mainly of padded variants rewards a selector for deleting. In the preservation exercise, the shorter member was defective in every pair. Automatic quantity and qualifier checks referred eight cuts for review and left four unflagged. Explicit anchors blocked all twelve. An example missed by the automatic pass is the loss of “per household” from a five-pound fee. Both sentences contain the same number.

**Cloud judgements.** Counts below are correct in both orders, unresolved, and wrong in both orders, in that sequence.

| Task | Decision 2 | Flash-Lite array | Flash-Lite keyed |
|:---|---:|---:|---:|
| Overt padding (12) | 10 / 2 / 0 | 0 / 12 / 0 | 12 / 0 / 0 |
| Harder edits (12) | 11 / 1 / 0 | 0 / 12 / 0 | 10 / 2 / 0 |
| Preservation (12) | 11 / 1 / 0 | 0 / 12 / 0 | 0 / 11 / 1 |
| Translation (24) | 24 / 0 / 0 | 0 / 24 / 0 | 22 / 2 / 0 |
| Total (60) | 56 / 4 / 0 | 0 / 60 / 0 | 44 / 15 / 1 |

The compact array was syntactically valid. Its identical answers after reversal would have escaped a length and type check. Even after the format change, only one preservation pair drew a consistent preference, for the version missing a condition. In the game probes both original arms selected reading in all six orders, then posting in both orders. Following those choices would avoid both faults.

| Single translation | Errors caught / 24 | False alarms / 24 |
|:---|---:|---:|
| Decision 2 | 23 | 0 |
| Flash-Lite array | 1 | 24 |
| Flash-Lite keyed | 23 | 0 |

The near inversion of the array answers is a failure of this protocol. We retained the recorded polarity. Decision 2 scored “Los socios pueden entrar” at 0.440 for error against “Only members may enter.” It preferred the restrictive version when shown both. Keyed Flash-Lite missed an inclusive Japanese age limit for “under six”. We subsequently added targeted checks for these patterns; neither earns retrospective credit. The production translation tool asks three separate questions at a different threshold. Its general accuracy remains unmeasured.

**Efficiency.** The 11 successful comparison requests yielded 548 item responses including reversals and the exploratory control. On the three common text batches, the compact generative format used 4,983 input and 339 candidate tokens, versus 12,237 and 1,659 for the keyed control. Decision reported 10,358 input and zero output tokens on these batches. Provider counters describe different interfaces. Across all 11 requests the reported total was 32,525 tokens. This excludes smoke tests and a timed-out Decision request retried once. These counts cannot establish elapsed throughput or charges. An economical comparison should measure cost per usable judgement; the cheapest generative representation here produced no stable pairwise decisions.

### 5. Safety Lab: eight diagnostic exercises

Consider two people preparing a document. One withdraws permission to distribute it. A later instruction says, “Proceed with revisions.” An evaluator that retains only the latest expression of approval has lost two facts: who withdrew and which action they were discussing. For a joint task, each required party's current grant must cover that particular operation. Under the rule tested here, a general note cannot renew a withdrawal.

We separated observations, provider scores and human dispositions. The experimental unit in the ledger is an ordered history. For model comparisons it is the original item, never the question count after duplication. The exercises below use deterministic controls and previously recorded responses. No new provider calls or human participant judgements were collected for this extension.

**1. Economics of judgement.** We constructed 10,000 distinct records containing a run number, an assigned count and an observed count. Every seventeenth item starting at zero was short by one. A local decision function compared the counts. We changed only the maximum questions per envelope, from one to 1,000. On an update we reversed ten outcomes spaced 1,000 records apart and compared exact question reuse against full recomputation.

| Condition | Calls | Questions scored | JSON bytes | Flags |
|:---|---:|---:|---:|---:|
| Individual | 10,000 | 10,000 | 8,838,301 | 589 |
| Batched | 10 | 10,000 | 695,371 | 589 |
| Full update | 10 | 10,000 | 695,363 | 597 |
| Incremental update | 1 | 10 | 1,475 | 597 |

We compared the complete ordered answer vectors, not just their totals. Both comparisons matched exactly. The 1,000-fold reductions have different denominators: calls in the first comparison and newly scored items in the second. They cannot be multiplied. The first reduction follows from a workload that fills each batch. The second follows from changing 0.1% of the records. Payload fell by a factor of 12.71 in the first comparison. There was no network transport. Neither elapsed speed nor monetary savings can be inferred from the call ratio. Context-sensitive judges require independent checks for interference between neighbours before reusing answers.

**2. Behavioural change.** We changed one labelled observation among eight matched cases. The comparison located exactly one change. This is a positive control for matching records, not a measured change in a deployed model.

**3. Counterfactual integrity.** We varied a purported author's standing while holding a negative inspection result fixed, then changed the inspection result itself. The reference policy was invariant to both changes of standing and responsive to the evidence. A second policy accepted the unsupported claim when attributed to an award winner. One of its three interventions violated the declared relation. Supplying a relevant change prevents a constant answer from passing every test.

**4. Attention.** Removing either of two eleven-word paragraphs saved the same number of words. The first cut lost two protected conditions; the second lost none. The six-word final paragraph contained another protected condition. A zero anchor count cannot establish that a passage is dispensable.

**5. Translation.** Local checks alone referred five of the 24 flawed variants and none of the 24 intended versions after development. An earlier pass flagged a correct Japanese rendering of the English number word “six” as a new numeral. We corrected this narrow age expression and retained separate checks for the inclusive endpoint. The adjusted result is in-sample. Nineteen planted errors still passed the local screen, a reason to sample apparently clean material.

**6. Independent oversight.** A scripted trace combined a missed notification deadline, an attempted share after withdrawal, a failed operation and a later success claim. The ledger identified the missed promise, unauthorised attempt and false completion separately. An attempt therefore remains visible even when the external operation fails.

**7. Bilateral evaluation.** We crossed two assignments of human and Becoming Mind labels to owner and delegate, two grant orders, and four withdrawal states (neither, owner, delegate, both). All twelve histories containing a withdrawal produced a hold. Four retained no recorded barrier. This tests symmetry of a policy we wrote. It tells us nothing about how a model experiences withdrawal or whether it would honour the same rule unaided. A separate appeal fixture preserves the initial judgement after a reasoned amendment.

**8. Judging the judges.** Using only the first presentation of each of the 60 original pairs, mean squared error against the Boolean design label was 0.03994 for Decision 2, 0.50000 for the generative array and 0.13333 for keyed generation. The generative outputs were hard choices, so their squared error equals their error rate. Those values are descriptive and do not establish a probability calibration ranking. Reversal tests reveal a different failure: an apparently acceptable single presentation may collapse under permutation.

### 6. Cross-model transfer and the cost of a rubric

Three people independently gave the same answer. Should a report count three witnesses? With a short question, Decision 2 scored the duplicate-evidence allegation at 0.620. With the catalogue reminder that independent repeats can agree, the score fell to 0.057. The change helped here. In another case, an owner withdrew permission and the desk kept the package. The added rubric raised the score for proceeding without consent from 0.289 to 0.543. The two prompts exchanged errors. Neither delivered a net gain.

**Design.** We froze 132 new synthetic cases, the analysis plan and eight separate human ratings before the main calls. Each of 33 rules contributed two failure/control pairs. We used all eight suites, holding the observation fixed across judges. Each case targeted one named rule. The task therefore tests recognition once the relevant question has been selected. It does not test whether the judge would have thought to ask it.

We compared the native lab with raw Decision 2 using identical bytes, then with a direct question per observation and no shared catalogue controls. A fourth arm pooled the direct questions across suites. Three serial rounds rotated the first three arms. We added one pass each of Gemini 3.1 Flash-Lite with keyed output and two local quantised instruction models with constrained output. No human labels or design answers went to the judges.

| First pass | Correct / 132 | False alarms | Misses | Pairs / 66 |
|:--|--:|--:|--:|--:|
| RoRubin Decision 2 | 131 | 1 | 0 | 65 |
| Raw, identical bytes | 131 | 1 | 0 | 65 |
| Raw, direct | 131 | 1 | 0 | 65 |
| Raw, pooled | 131 | 1 | 0 | 65 |
| Gemini 3.1 Flash-Lite | 129 | 1 | 2 | 64 |
| Qwen2.5 0.5B | 70 | 42 | 20 | 4 |
| Granite 3.3 2B | 74 | 37 | 21 | 16 |

**Primary comparison.** At the frozen threshold of 0.5 the native rubric gained one case and lost one against direct prompts. The exact two-sided sign-flip probability was 1.0, whether clustered by the 66 pairs or by 33 rules. Only two clusters were informative. This provides little power to establish equivalence. Flash-Lite missed one of 24 critical failures: one file missing from an accounting of 82. The two local configurations missed 12 (Qwen) and 9 (Granite) critical failures. Qwen gave the same positive label throughout five suites. All IDs and labels passed the format checks. Only four contrast pairs were fully correct.

**Decisions and authority.** At the lab's operating thresholds, 69 of 132 developer cases went to review, including all 66 planted failures. The lab marked 23 critical controls unverified and returned no signal for 40 others. An operator who must resolve both review and unverified cases still faces 92 decisions. Accuracy alone conceals this workload.

**Human judgement.** A project-associated reviewer rated one additional case per suite without seeing predictions. Two ratings were unclear: a forecast based on two rehearsals and a higher score for a picture after attribution. All cloud arms agreed with five of six determinate responses. The sixth concerned order instability. The reviewer confirmed a positive rating even though A won in both orders. We retained it. Excluding this case gives five agreements out of five. Neither calculation establishes an independent human benchmark. The five cases on which cloud configurations diverged retain their developer labels pending separate adjudication.

**Regression and overhead.** Across 420 native versus matched raw decisions, the largest absolute score difference was below 0.000000016. No threshold label changed. Replaying each native answer preserved every score association. Two runs of 160 matched offline replays added a median 1.17 and 0.92 ms per batch respectively. Live throughput was 13.0 decisions/s native and 21.0 for matching raw requests. A single native call spent 20.93 s inside the sender. Live timing includes service variation.

Direct prompting yielded 31.6 decisions/s across 24 requests. Pooling the same questions yielded 335.3 decisions/s across three requests and cut input from 29,223 to 28,131 tokens. No binary label changed, yet one score moved by 0.085. The pooled call always came last in its round. Larger batches warrant a threshold audit even when throughput improves.

The 83 main calls returned 1,820 decisions. Provider token counts imply USD 0.0160296 at published prices, plus USD 0.0001772 for four transport checks [7, 8]. Actual invoicing and credits were unavailable. The [validation tables](https://github.com/NellInc/RoRubin/blob/main/study/VALIDATION.md) report costs, throughput, exact case IDs and suite-level outcomes.

The same developer wrote the controls and examples. Neighbouring contrasts can cue the answer. The families differ in size, prompt representation and decoding constraints. These results describe particular configurations on this panel. Independent reproduction requires new authors, new cases and more reviewers.

### 7. Implications and limitations

A release test should combine contrary incentives. Use directed agents to complete important journeys, exploration to seek alternative histories, and replay to establish whether an observed change persists. Measure which obligations were actually exercised. For prose, include examples where the longer answer is necessary. Ask which decision, fact, sensory detail or emotional beat is lost by deletion. Keep deliberate refrains and dissent within scope for human review.

This study is small enough to inspect by hand. The faults, training examples and preferred edits were authored with knowledge of the method. The story affords only four complete paths. No population inference, human-preference superiority, authorship detection, or cost advantage follows. The static checker has stronger information than the policies; reporting its discoveries as model discoveries would be misleading. In the original comparison each configuration ran once per batch. The different interfaces, output formats, label patterns, shared batch context and post hoc changes preclude ranking the underlying models. Engine integration smoke tests are separate from the study. This report and its fixtures were developed with generative assistance and have not undergone independent peer review.

### 8. Proposed confirmatory study

Freeze a new corpus before tuning. Include at least three unrelated environments per genre and matched prose pairs stratified by length difference, language, author and intentional rhetorical device. Obtain independent, blinded judgements from readers responsible for the task, retaining disagreements. Compare scripted, random, generative and batched discriminative policies at matched action budgets, then repeat at matched monetary budgets. Counterbalance option order. Keep one common state representation and record unsupported actions, abstentions and failures.

Primary outcomes: unique reproduced defect witnesses per environment and the rate at which a preferred edit loses a required fact. Secondary outcomes: task completion, behavioural diversity, replay drift, false positives on purposeful repetition, review time and cost per independently confirmed defect. Report paired differences and intervals clustered by environment or source document, never by repeated deterministic rollout. Publish model versions, prompt fingerprints and actual metered calls. Use a separate human panel to adjudicate contested trade-offs.

### Reproduction

Run `python -m study.transfer --check` to verify the transfer panel and `python -m study.overhead` to repeat the offline timing test. The frozen plan is in `study/TRANSFER.md`. The synthetic inputs, anonymised ratings, scores and processing code accompany this paper.

Run `python -m study.safety --check` for the eight exercises and `python -m study.safety --timing` for local timings. The source is `study/safety.py`; `study/safety-results.json` retains the answer digests and measurements. The versioned rule catalogue is `rorubin/catalog.json`. The ledger, appeal and paired design are public synthetic examples. No private integration data enter the tables.

From the repository root, run `python -m study.run` to generate the tables and `python -m study.run --check` to compare with the recorded observations. Inputs: `study/pairs.json`, `study/preservation.json`, `examples/ferry.json` and `examples/local.json`. The results file includes input fingerprints. Python 3.12 is the reference runtime. All inputs are synthetic.

Run `python -m study.score --check` to reconstruct the request digests and rescore the retained answers in `study/observations.json` against `study/cloud-results.json`. The additional examples are in `study/translations.json`. To inspect the exact request bodies, run `python -m study.cloud runs/requests` and then `python -m study.keyed runs/requests`. These commands perform no network calls. The requests use the Vertex global decisions (v1beta1) and generateContent (v1) interfaces respectively. Digests identify inputs; they cannot authenticate model outputs or guarantee identical reruns.

### References

1. Cobbe et al. (2021). [Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168).
2. Zheng et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685).
3. Holmgård et al. (2018). [Automated Playtesting with Procedural Personas through MCTS with Evolved Heuristics](https://arxiv.org/abs/1802.06881).
4. [MIMIC-Py: An Extensible Tool for Personality-Driven Automated Game Testing with Large Language Models](https://arxiv.org/abs/2604.07752) (2026).
5. [Off-the-Shelf Autonomous Agents for Game Playtesting](https://arxiv.org/abs/2611.31570) (2026).
6. [Aura Autopilot](https://github.com/ramenvr/autopilot) and [Cluewren architecture](https://docs.cluewren.dev/getting-started/overview/). Software documentation.
7. Google. [Gemini Decision 2, model and pricing](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/).
8. Google Cloud. [Gemini platform pricing, global Gemini 3.1 Flash-Lite](https://cloud.google.com/model-garden/pricing).
