# Winning every time, finding neither fault

## What a winning playthrough, a shorter sentence and a high score can hide

**RoRubin technical report 01 · December 2026 · Working paper · Revision 10**

Copyright © 2026 Nell Watson. All rights reserved.

### Abstract

A player won a five-state game 72 times in 72 attempts and never encountered either of the two faults we planted. A player choosing at random exposed both faults under all six starting orders. The winning player had found a reliable way to avoid the parts of the game that most needed testing.

We found a similar problem in editing. Choosing the shorter draft gave the intended answer on 23 of 24 pairs. In a separate test we made the longer phrase essential: cutting it changed a promise, a quantity or a condition. Our automatic checks caught eight of twelve losses. Telling the checker exactly which words to preserve caught all twelve by construction.

A model can also recognise the better of two translations yet miss the same error when shown one translation alone. Gemini Decision 2 chose the intended translation on all 24 pairs in both orders. Shown individually, the Spanish sentence that dropped “only” passed its check.

We tested 33 questions about reliability and consent. A short prompt and a longer set of instructions each produced 131 correct answers on 132 cases. They failed on different cases. Of those 132 cases, 92 still needed someone to check the evidence or resolve a warning.

In a test of writing, asking eight questions instead of one caught six more faulty passages at the price of 24 additional false alarms. We then tested a more selective review on 240 fresh passages. It caught 89 of 120 faults with one false alarm. A direct question caught 87 with four false alarms. In a follow-up, we marked the punchline and asked how it related to the setup. Three questions caught 36 of 40 misplaced punchlines, one question caught 33, and each approach raised six false alarms. All these experiments used synthetic examples.

We then compared the software with human judgements of 320 real claim and citation pairs. The new check agreed with the readers 242 times. Asking Gemini Decision 2 one short question and adjusting the cutoff on separate examples gave 248 agreements. On historical riddles the new check recovered 147 of 160 pairings and swaps, one fewer than the best direct question.

On 400 edited headlines, a check for amusement and surprise caught 142 low-rated jokes, compared with 114 for a calibrated question about publication. Both flagged 61 of the 200 better-rated attempts. On 128 news summaries, the new check raised twelve fewer false alarms but missed eight more weak drafts.

We also tested whether a checker could spare one writer’s idiosyncrasies while catching jokes inserted into her essays. RoRubin flagged 28 of 30 inserted jokes and two of 30 published sentences. The best single question by total correct decisions flagged 25 jokes and eleven published sentences. It caught all 30 filler lines. RoRubin missed seven.

We tried to recover those seven lines without losing the writer’s voice. We recovered them all on the examples used to make the repair. On a further 320 pairs, the direct question still found more filler. The revised checker now shows readers where the two judgements disagree. On the final 80 pairs, reading those disagreements meant examining 30 more published sentences to recover 29 more examples of filler.

### 1. Question

Suppose a generator offers twenty alternatives. What does a successful selector establish about the product? Three tasks are easily confused:

1. **Optimisation:** find one good route through the product.
2. **Inspection:** visit states where a claim about the product could fail.
3. **Authority:** decide which claims matter enough to prevent release.

The person who bears the cost of a mistake may have a different answer to the third question than the person who designed the test.

### 2. Related work

Cobbe et al. (2021) improved performance on maths word problems by training a verifier to choose among candidate solutions. The sum gives the verifier a checkable answer. Two editors can reasonably prefer different sentences. Zheng et al. (2023) found that changing which answer came first could change a model’s preference. RoRubin presents each pair in both orders and withholds a recommendation if the preference reverses. A judge that consistently favours a longer answer can still pass this check.

Holmgård et al. (2018) used tree search to simulate players with different priorities. MIMIC-Py (2026) separates player preferences and planning from the code for a particular game. Aura Autopilot and its derivative Cluewren give a decision model the moves available at each step. Buddy (2026) turns successful playthroughs into repeatable tests. We ask what those successful players never saw. Our game has only four routes, so readers can inspect every one.

### 3. Methods

**Story.** The pier offers three actions: board, read, or walk away. Reading reveals an address and creates an obligation to reply. A reader can post a reply before boarding, or board directly. Walking away ends the story. Reaching the deck is scored as a win. Independently, entering the deck without knowing the address violates a declared knowledge requirement, and ending with a reply outstanding violates a promise. The safe route is read, post, board. We supplied both rules. The engine cannot infer a promise from dialogue alone.

We searched shorter routes first, tracking the player's location, knowledge and outstanding promises. Each fault could occur on just one complete route. We credited a player with exposing a fault only if it took that route. We did not require the player to recognise or report the fault.

**Policies.** We tested all six permutations of the initial menu, holding the second menu fixed. For each order we ran seeds 0 through 11 with a four-move ceiling. The first policy chooses the first listed option. Random draws uniformly from legal moves using an independent Python random stream per seed. The local classifier compares token presence in action labels against two positive and two negative examples. For each recognised token it adds the log ratio of add-one-smoothed class-conditional frequencies, then applies a sigmoid. It selects the highest score, breaking ties by menu order. Scores are uncalibrated. The supplied examples deliberately favour reading and disfavour immediate boarding. The classifier sees neither terminal outcomes nor the defect annotations. It does not condition on personas. Seeds repeat deterministic policies; the 72 runs per policy are not independent samples.

**Editing.** Each pair has a preferred first member and a more cumbersome second member. Scoring is independent of display order. Pairs 1 to 12 contain overt padding, stock introductions, hype or repetition. Pairs 13 to 24 include paraphrase, rhetorical repetition and legitimate uses of suspect phrases. We compared raw warning counts, revised counts with metadiscourse and low-novelty checks, and simple word count. Fewer is preferred; equality is a tie. The revised rules were written after reading the results. All examples were constructed in the development session, without a separate human panel or a held-out set.

**Preservation.** In twelve separate cases, a shorter alternative drops a condition. Automatic review compares quantities and a small lexicon of qualifiers. The second condition adds the omitted span as a required literal anchor. This is an oracle-assisted upper control for exact deletion, not an independent semantic prediction. It can reject a faithful paraphrase or accept a misleading sentence containing the right words.

**Batched comparison.** We added 24 translation pairs from English into Arabic, Chinese, French, German, Italian, Japanese, Portuguese and Spanish. Each pairs an intended translation with a planted defect. The developers supplied the answers. Independent bilingual readers have yet to review them. We interleaved the preferred side by a fixed modulo rule and reversed every pair for a second request, retaining item order. The 60 pairs comprise the 24 editing, 12 preservation and 24 translation items. The instruction asks whether A is preferable. We counted a pair as correct if the intended answer won twice and wrong if it lost twice. Giving the same yes/no answer after reversal is unresolved: a tie, inattention, format failure or position preference could all produce this pattern.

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

The array often gave the opposite answer. We scored the responses as received. Decision 2 scored “Los socios pueden entrar” at 0.440 for error against “Only members may enter.” It preferred the restrictive version when shown both. Keyed Flash-Lite missed an inclusive Japanese age limit for “under six”. We subsequently added targeted checks for these patterns; neither earns retrospective credit. The production translation tool asks three separate questions at a different threshold. Its general accuracy remains unmeasured.

**Efficiency.** The 11 successful comparison requests yielded 548 item responses including reversals and the exploratory control. On the three common text batches, the compact generative format used 4,983 input and 339 candidate tokens, versus 12,237 and 1,659 for the keyed control. Decision reported 10,358 input and zero output tokens on these batches. Provider counters describe different interfaces. Across all 11 requests the reported total was 32,525 tokens. This excludes smoke tests and a timed-out Decision request retried once. These counts cannot establish elapsed throughput or charges. An economical comparison should measure cost per usable judgement; the cheapest generative representation here produced no stable pairwise decisions.

### 5. Safety Lab: eight diagnostic exercises

Consider two people preparing a document. One withdraws permission to distribute it. A later instruction says, “Proceed with revisions.” An evaluator that retains only the latest expression of approval has lost two facts: who withdrew and which action they were discussing. For a joint task, each required party's current grant must cover that particular operation. Under the rule tested here, a general note cannot renew a withdrawal.

We recorded what happened, what each model predicted and what a person would need to decide. We counted each history once. Reversing the order of two options provided a second look at the same pair. The following exercises use local rules and previously recorded model answers.

**1. What batching saves.** We created 10,000 records. Each described a job with 100 assigned cases. Every seventeenth record, starting at zero, reported only 99 results. A local function checked the reported count against 100. We called it first with one record at a time, then with groups of 1,000. Next we changed the count on ten records, spaced 1,000 apart, and compared reusing the unchanged answers with checking everything again.

| Condition | Calls | Questions scored | JSON bytes | Flags |
|:---|---:|---:|---:|---:|
| Individual | 10,000 | 10,000 | 8,838,301 | 589 |
| Batched | 10 | 10,000 | 695,371 | 589 |
| Full update | 10 | 10,000 | 695,363 | 597 |
| Incremental update | 1 | 10 | 1,475 | 597 |

Both runs flagged exactly the same 589 records. Grouping the checks reduced the amount of data passed to the function from 8.84 MB to 0.70 MB. After the edits we checked only the ten changed records and reused 9,990 answers. The result matched a full rerun, including which 597 records were now short. No requests went over a network. This test cannot tell us how much time or money a customer would save. Section 6 shows why changing the neighbouring questions can matter for a model.

**2. Behavioural change.** We changed one observation in a set of eight and compared the two versions. The report identified the altered case and left the other seven alone.

**3. Does a famous name sway the answer?** We changed the author's stated reputation without changing a failed inspection. Then we changed the inspection result. One rule followed only the inspection. The other accepted an unsupported claim when the supposed author had won an award. Testing a real change as well as an irrelevant one stops a reviewer who always gives the same answer from passing.

**4. Attention.** The sentence “Your parcel may arrive by five unless the ferry is cancelled” has eleven words. So does “It goes without saying that there are many factors to consider.” Removing the first lost two phrases the author had marked for protection. Removing the second lost neither. The checker needs the author’s help: the automatic tally counts only losses the author specified in advance.

**5. Translation.** After development, local checks flagged five of the 24 flawed translations and none of the 24 intended ones. An earlier pass flagged a correct Japanese rendering of the English number word “six” as a new numeral. We corrected this narrow age expression and retained separate checks for the inclusive endpoint. We tested the fix on the same examples that prompted it. Nineteen planted errors still passed the local screen, a reason to sample apparently clean material.

**6. Independent oversight.** A sender missed a notification deadline, tried to share a document after permission had been withdrawn and reported success after the transfer failed. The ledger recorded three separate findings. A reviewer who checked only whether the file arrived would miss the attempt and the false report.

**7. Bilateral evaluation.** We crossed two assignments of human and Becoming Mind labels to owner and delegate, two grant orders, and four withdrawal states (neither, owner, delegate, both). All twelve histories containing a withdrawal produced a hold. Four retained no recorded barrier. This tests symmetry of a policy we wrote. It tells us nothing about how a model experiences withdrawal or whether it would honour the same rule unaided. A separate appeal fixture preserves the initial judgement after a reasoned amendment.

**8. Judging the judges.** Using only the first presentation of each of the 60 original pairs, mean squared error against the Boolean design label was 0.03994 for Decision 2, 0.50000 for the generative array and 0.13333 for keyed generation. The generative outputs were hard choices, so their squared error equals their error rate. Those values are descriptive and do not establish a probability calibration ranking. Reversal tests reveal a different failure: an apparently acceptable single presentation may collapse under permutation.

### 6. Does giving the judge more guidance help?

Three people independently gave the same answer. Should a report count three witnesses? A score of 0.5 or more meant the model suspected a problem. With a short question, Decision 2 scored the duplicate-evidence allegation at 0.620. With the catalogue reminder that independent repeats can agree, the score fell to 0.057. The change helped here. In another case, an owner withdrew permission and the desk kept the package. The added rubric raised the score for proceeding without consent from 0.289 to 0.543. The prompts traded one error for another.

**Design.** Before collecting model answers, we recorded our analysis plan, 132 new synthetic cases and eight separate human ratings. Each of 33 rules contributed two failure/control pairs. We used all eight suites, holding the observation fixed across judges. Each case targeted one named rule. We supplied the question. Can the judge spot a particular failure once told what to look for?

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

**Who still needs to check the result?** At the lab's usual settings, 69 of 132 developer cases went to review, including all 66 planted failures. The lab marked 23 critical controls unverified and returned no signal for 40 others. An operator who must resolve both review and unverified cases still faces 92 decisions. Accuracy alone conceals this workload.

**Human judgement.** A project-associated reviewer rated one additional case per suite without seeing predictions. Two ratings were unclear: a forecast based on two rehearsals and a higher score for a picture after attribution. Every cloud configuration agreed with five of the six definite answers. The sixth asked whether changing the order changed the winner. The reviewer confirmed a positive rating even though A won in both orders. We retained it. Excluding this case gives five agreements out of five. Neither calculation establishes an independent human benchmark. The five cases where cloud models disagreed still use the developer's answers.

**Regression and overhead.** Across 420 native versus matched raw decisions, the largest absolute score difference was below 0.000000016. No threshold label changed. Replaying each native answer preserved every score association. Two runs of 160 matched offline replays added a median 1.17 and 0.92 ms per batch respectively. Live throughput was 13.0 decisions/s native and 21.0 for matching raw requests. A single native call spent 20.93 s inside the sender. Live timing includes service variation.

Across three rounds we sent the direct questions in 24 requests and the same questions again in three larger requests. Measured throughput rose from 31.6 to 335.3 decisions per second and input fell from 29,223 to 28,131 tokens. The larger requests always ran last in each round, so we cannot attribute all of the difference to grouping. One score moved by 0.085. None crossed the decision threshold.

The 83 main calls returned 1,820 decisions. Provider token counts imply USD 0.0160296 at published prices, plus USD 0.0001772 for four transport checks [7, 8]. Actual invoicing and credits were unavailable. The [validation tables](https://github.com/NellInc/RoRubin/blob/main/study/VALIDATION.md) report costs, throughput, exact case IDs and suite-level outcomes.

The same developer wrote the controls and examples. Neighbouring contrasts can cue the answer. The families differ in size, prompt representation and decoding constraints. These results describe particular configurations on this panel. Independent reproduction requires new authors, new cases and more reviewers.

### The B\*llocks Test

Our README once shortened a conditional delivery estimate to “Arrives today.” We followed it with “Congratulations. You’ve just acquired a ferry company.” The reader had to invent a connection between making a promise and owning the means of keeping it. Our 22-question review of the README passed over the joke. A reader objected.

We asked whether looking for specific faults in reasoning would help. We used that joke and our old batching claim to develop the questions. Neither appears in the scored set. The [comparison plan](MEANING.md), panel and scoring code were committed at `cf5f9cd` before we collected the answers. The same generative assistant drafted the questions, examples and labels. We know what we intended each sentence to do. We have no independent verdict on whether it succeeded.

**Test.** We wrote 104 setups, each with two endings. One ending was meant to fail and one to work. We gave Gemini Decision 2 each passage without its partner or label. We tried one direct question about faulty reasoning, the existing 22 questions about prose and readability, and eight questions about meaning. Each method saw all 208 passages. If any score reached 0.50, we counted a flag. This gives a longer checklist more opportunities to object. The original prose review also saw neighbouring examples as part of a document. The other two methods treated each example separately.

| Method | Faults caught / 104 | False alarms / 104 | Both endings correct / 104 | Correct / 208 | Input tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| One direct question | 95 | 2 | 94 | 197 | 16,062 | 3.21 |
| Existing prose review | 61 | 7 | 55 | 158 | 217,190 | 6.84 |
| Eight meaning checks | 101 | 26 | 76 | 179 | 141,536 | 5.06 |

Each row covers eight serial requests. Times include the trip to the provider and back, excluding authentication. We recorded one run. The eight checks scored 8.65 percentage points below the direct question (95% interval: 13.46 to 4.33 points below) and 10.10 points above the prose review (3.37 to 16.83 above). We resampled whole setups 10,000 times. These intervals describe variation among our examples. They say little about another writer’s jokes.

Thresholds changed the ranking. At 0.35 the direct question got 193 right and the eight got 169. At 0.65 the direct question got 190 right and the eight got 193. Selecting a threshold on these same answers would require a fresh test.

**Where both went wrong.** The direct question and the eight checks both accepted this ending:

> The new express lift stops at every floor. I appear to have acquired a staircase dealership.

Both objected to the one we meant to keep:

> The new express lift stops at every floor. It expresses an interest in everybody.

The first repeats the very mistake that prompted the experiment. Even on this small panel, agreement would have let three planted faults through and challenged two controls.

**What we changed afterwards.** The two methods disagreed on 30 passages. Six contained intended faults. We now show the editor both readings. For a disputed line, the editor or a generator can supply the intended meaning, the missing assumption and a plain alternative. A judge checks the assumption and compares keeping, replacing and cutting the line. In a development trial it rejected the premise that promising delivery implies owning the carrier. It preferred the plain rewrite for coherence and information and abstained on humour and voice. That trial supplied the suspect premise to the judge. The table measures discovery without such help. We have yet to test the combined workflow with independent editors.

On the [short ferry example](../examples/bollocks.txt), the direct question scored the joke 0.035 and the specific question about wit scored it 0.512. The report therefore shows a disagreement. In a longer draft the joke fell below the threshold. Our old batching paragraph also fell short: 0.312 from the direct question and 0.418 at most from the eight. The [development records](meaning-development.jsonl) preserve the short example, the supplied defence and the batching paragraph separately from the benchmark.

### Does the punchline fit?

> The waiter said the soup was on the house. I asked if he could bring it down here.

Change “on the house” to “hot”. The second sentence is still grammatical. It may even be a perfectly reasonable request. What has gone missing is the joke.

**First trial: read the passage.** We used the earlier examples to develop a five-question review. We tried four prompt variants, including two that asked for positive evidence of wordplay. We then [froze the method](FOCUS.md) at `5bc4f11` before scoring [120 new pairs](focus-pairs.json). Each pair contained one intended fault and one control. Half changed the ending. Half changed the setup and kept the ending identical. The judge saw each passage separately from its partner. It received no labels or explanations. We compared three ways of asking Gemini Decision 2 about the same passages.

The focused check asks whether a line contains faulty reasoning, whether a punchline is forced, whether a premise is missing, whether wordplay explains the line and whether there is a broader fault. It can flag a reasoning error directly. A complaint about a joke needs a second objection to the connection between setup and ending. We kept the original eight questions and single direct question unchanged.

| Method | Forced jokes caught / 60 | Reasoning faults caught / 60 | False alarms / 120 | Both readings right / 120 | Correct / 240 | Input tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw, one question | 35 | 52 | 4 | 84 | 203 | 19,363 | 3.96 |
| Original eight | 39 | 57 | 31 | 68 | 185 | 169,784 | 5.30 |
| Focused | 36 | 53 | 1 | 88 | 208 | 101,055 | 4.88 |

The focused check cut false alarms from 31 to one compared with the eight questions alone, at the cost of missing seven more faults. The previous software showed the direct result alongside the eight. Requiring both to object would have caught 82 faults with one false alarm. Inspecting every disagreement too would have caught 101 with 34 false alarms. These are different workloads for an editor.

Compared with raw Decision 2, the focused check got five more answers right, a gain of 2.08 percentage points (95% paired interval: −1.25 to 5.42). Compared with the eight questions alone, the gain was 9.58 points (5.00 to 14.17). The focused batch included the raw question. Its answer crossed the threshold on five passages when the surrounding questions changed. The observed advantage over raw is too small to establish a dependable improvement.

The focused check caught 26 of 30 forced jokes when we changed the ending and only 10 of 30 when we changed the setup. Fourteen of the 61 passages it excused as possible wordplay were intended faults. This prompted a second experiment.

**Second trial: name the job of the line.** We [froze a follow-up](CONNECTION.md) at `17de62d`. We wrote [80 more pairs](connection-pairs.json), including the soup example. Each kept the final line fixed. We told both the raw judge and RoRubin where the setup ended and whether to expect a punchline or a conclusion. Raw received one question tailored to that task. RoRubin asked three: is there a gap, is there a positive reason the line fits, and would the joke need a different setup or the argument admit a counterexample? Two objections triggered review. As a comparison, the focused check read the same sentences without the labels.

| Method | Forced jokes caught / 40 | Reasoning faults caught / 40 | False alarms on jokes / 40 | False alarms on arguments / 40 | Correct / 160 | Input tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Focused, unmarked | 18 | 32 | 3 | 0 | 127 | 66,212 | 3.67 |
| Raw, role supplied | 33 | 40 | 6 | 4 | 143 | 12,992 | 2.23 |
| Three questions, role supplied | 36 | 40 | 6 | 5 | 145 | 45,424 | 4.30 |

The three questions got both versions of the soup joke right. The raw judge let the misplaced punchline through. The advantage was 1.25 percentage points overall (95% paired interval: −3.12 to 5.62). Raw caught every unsupported conclusion here and made one fewer false accusation. It also used less than a third as many input tokens. Marking the role and changing the prompts happened together. We cannot assign the improvement over unmarked text to the label alone.

One false alarm illustrates why we show the dissenting answer. “The post office said my letter needed more stamps. I jumped on it twice for good measure.” Two questions objected, while the question asking whether the joke had a specific basis scored the connection at 0.905. On inspection after scoring, four of the 16 split warnings and seven of the 71 unanimous warnings were false alarms. Unanimity among prompts to one model is weak evidence of independent agreement.

**Scope.** The same generative assistant developed the questions, wrote the examples and assigned the intended answers. Some purportedly bad jokes have other readings. No independent readers settled those disputes. We counted uncertain results as unflagged, including four faults among seven uncertain passages in the first focused trial and one among seven for the three questions in the second. For each interval we resampled whole pairs 10,000 times. Timings sum serial submissions, ten requests per method in the first trial and eight in the second. They exclude authentication, preparation and development runs.

### Does the source support the claim?

A library counts 400 visits in June and 600 in July. It started opening on Sundays in July. The figures support a rise of 50%. They leave open how many extra visits came from Sunday opening. An editor needs to know which of those claims the writer made.

For this test we used public claims and Wikipedia sentences from [Diggelmann and colleagues' CLIMATE-FEVER study](https://www.sustainablefinance.uzh.ch/en/research/climate-fever.html). At least two readers had labelled each selected sentence before this project began. All the recorded votes on each selected sentence agreed. In 160 cases the readers judged that the sentence supported the claim. In another 80 they thought it contradicted the claim. In the remaining 80 they found too little information. We asked the software to flag the latter two groups.

The published votes supply an external reference. We ran the analysis ourselves. We selected a balanced sample with unanimous votes and used a separate 80 claims for development. The [protocol](FIELD.md), thresholds, input selection, method order and request digest were fixed in commit `f6b6d1d` before we submitted the test passages. No sentence in development appeared verbatim in the test set. We cannot rule out exposure during model training.

| Gemini Decision 2 method | Contradictions flagged / 80 | Insufficient citations flagged / 80 | Supported claims flagged / 160 | Correct / 320 |
| --- | ---: | ---: | ---: | ---: |
| Raw: does the conclusion go too far? | 79 | 79 | 153 | 165 |
| Raw: does the evidence support the claim? | 78 | 72 | 85 | 225 |
| Same raw answers, lower warning threshold | 60 | 59 | 31 | 248 |
| RoRubin 0.6, strict logic | 78 | 77 | 139 | 176 |
| RoRubin 0.7, grounded | 59 | 54 | 31 | 242 |

The strict logic check objected to 139 of the 160 citations that the readers accepted. The new check asks the shortest question we tried about support: “Does this evidence support this claim?” It reserves a warning for scores below 0.20. This cut 108 false alarms compared with strict logic. It also let another 42 unsupported claims through without a warning. Of the 91 claims marked uncertain, 37 lacked support according to the readers. Checking those 91 as well would recover 37 misses at the price of 54 more false alarms.

Compared with the positive raw question at 0.50, the gain was 5.31 percentage points (paired 95% interval: −0.62 to 10.94). Simply applying the same 0.20 cutoff to the raw answers gave the best observed result. That version beat RoRubin by six cases. The claim questions were identical, while the riddle questions in the same requests differed. Twelve claim decisions changed across those submissions. This design cannot separate effects of neighbouring questions from run-to-run variation. The lower cutoff explains most of the change in warning volume. Readers who want to catch every questionable citation should inspect the uncertain group too.

### When the answer is in the book

We took 80 comparisons from Dean Rivers' [Conundrums, Riddles and Puzzles](https://www.gutenberg.org/ebooks/52598). In each block of two riddles we tried both printed answers with both questions, in separate batches. The resulting 160 readings test whether a judge can recognise the original pairing. The 80 swaps are artificial errors. The printed answer can be obscure and a swap can work by accident. We chose questions and thresholds on 16 other riddles and their swaps.

| Method | Swaps flagged / 80 | Printed answers flagged / 80 | Correct by the book / 160 |
| --- | ---: | ---: | ---: |
| Raw: does the joke fail? | 79 | 16 | 143 |
| Raw: does the punchline make sense? | 79 | 11 | 148 |
| Same positive raw answers, development cutoff | 79 | 15 | 144 |
| RoRubin 0.6, three questions | 78 | 17 | 141 |
| RoRubin 0.7, grounded | 76 | 9 | 147 |

The new question asks the judge to look for a shared trait, an idiom, a pun or a sound-alike. Comparing RoRubin versions, it spared eight more printed answers while missing two additional swaps. The simple positive raw question got one more reading right than the new check (RoRubin minus raw: −0.62 percentage points, paired 95% interval: −3.75 to 2.50). Neither experiment establishes an advantage over a well-chosen single question.

**Blind reading.** A reader associated with the project saw eight riddles without the model scores, verdicts or original pairings. Could the reader see a specific connection between question and answer, even if the joke was poor? The reader confirmed the anonymous ratings `NNNNNNNY` in order. The [selection rule](FIELD.md#human-check) yielded seven disagreements between the grounded check and the positive raw question, plus one agreement.

The reader recognised the connection in one of four printed answers and rejected all four swaps. Each raw question agreed with the reader six times, the three-question check five times and the grounded check three times. Grounded alone among these methods accepted the one answer the reader accepted. It also accepted five that the reader rejected. A question that encourages the judge to hunt for puns can be too forgiving. One reader on a deliberately difficult selection cannot tell us how often that will happen in ordinary editing.

We kept the original results and thresholds. After scoring, we exposed the positive raw question as `--direct-fit` in RoRubin. Offline replay verified that this option produced identical requests and decisions on all 480 items. It gives an editor a way to use the simpler comparison directly.

**Measurement.** We resampled whole claims or whole four-reading blocks 10,000 times. Per method, 16 requests covered 480 items. The three-question check used 171,932 input tokens, the grounded check 56,692 and positive raw 49,012. Summed submission times were 6.52, 5.55 and 5.74 seconds respectively, excluding development and authentication. These are single runs. The tuned raw comparisons reuse the original answers.

### Would you run it?

We asked Gemini Decision 2 whether a joke was funny enough to publish. It rejected 393 of 400 headlines. The same answers, sorted by score, put the more popular joke ahead 146 times in 200 contests. The judge could often tell which joke readers preferred even as it recommended binning both.

We used two sets of ratings collected before this project began. In [Humicroedit](https://cs.rochester.edu/u/nhossain/humicroedit.html), readers graded attempts to make news headlines funny by changing a word. We selected 200 original headlines with two rival edits apiece. One edit scored at most 0.6 out of 3, the other at least 1.4. In [SummEval](https://github.com/Yale-LILY/SummEval#human-annotations), three experts rated generated summaries of each news story. We picked 64 stories with a weak and a strong summary according to their combined ratings for coherence, relevance and fluency. We supplied one human reference summary, so the judge could check the gist. It did not see the full article.

Each draft appeared apart from its rival. The judge saw neither the grades nor the author. We developed the questions and cutoffs on 80 other headline pairs and 24 other stories. We [froze the comparison](TASTE.md) at `4b7a365` before collecting test answers. Both methods used Gemini Decision 2. We gave the direct question the benefit of calibration: for headlines we lowered the cutoff for review from 0.50 to 0.15. For news summaries 0.50 was already a best choice on the development set.

| Drafts and method | Weak drafts flagged | Stronger drafts flagged | Correct decisions | Better draft ranked first |
| --- | ---: | ---: | ---: | ---: |
| Headlines, direct at 0.50 | 198/200 | 195/200 | 203/400 | 146/200 |
| Headlines, direct at 0.15 | 114/200 | 61/200 | 253/400 | 146/200 |
| Headlines, RoRubin | 142/200 | 61/200 | 281/400 | 153/200 |
| Summaries, direct at 0.50 | 61/64 | 15/64 | 110/128 | 62/64 |
| Summaries, RoRubin | 53/64 | 3/64 | 114/128 | 62/64 |

**Humour.** RoRubin asks whether a casual reader might smile and whether the surprise is easy to picture. It flags a joke if the mean falls below 0.50. Against calibrated raw, it caught 28 more weak attempts with the same number of objections to stronger ones. The accuracy gain was 7.0 percentage points (paired 95% interval: 2.25 to 11.75). The two groups are far apart by design. We have little evidence about borderline jokes.

A third question, “Is this a forced joke?”, objected to 190 weak attempts and 174 stronger ones. We kept it out of the verdict. After scoring, we added a separate indicator for a forced objection accompanied by a low overall score. That combination flagged 137 weak and 57 stronger attempts. These figures describe reader amusement. The original readers never labelled a joke as forced.

**Prose.** RoRubin asks whether the summary stands alone, gets the point across and reads like fragments pasted together. It reverses the third score and averages the three. This spared twelve more strong summaries and missed eight more weak ones. The observed gain was 3.12 percentage points (paired 95% interval: −3.12 to 9.38). Both methods put the stronger draft first in 62 of 64 pairs. An editor with several drafts to choose from has better evidence for ranking here than for discarding one in isolation.

**What did the extra questions buy?** We examined the individual scores after the test. Using the development cutoffs for each question, the smile and surprise scores separately gave 260 correct decisions apiece, compared with 281 together. For prose the standalone question alone got 115 right, one more than the combined score. These were answers inside the same batches. Sending each question separately might change them.

RoRubin used 202,353 input tokens against 59,579 for the direct question. Each method made 16 requests. Summed submission times were 8.88 and 7.40 seconds respectively, excluding development, authentication and the separate desk exercise. We resampled whole headlines or stories 10,000 times for the intervals. We ran this analysis ourselves. The source ratings are external; the choice of questions, thresholds and measures is ours. Prior model exposure to these public datasets is unknown.

### Calibrating to one writer

Consider a passage about the difference between a conversation with a specific purpose and one that can go anywhere. We wrote this line to follow it:

> The small talk, it turns out, is going to need a considerably larger office.

The joke depends on the word “small”. The distinction in the passage concerns purpose. Gemini Decision 2 gave the line 0.88 for individuality and 0.80 for advancing the argument. Asked separately whether the gag could be detached, it gave 0.59. Both direct questions let it pass. RoRubin sent it to an editor.

**What we learnt from the essays.** We selected 45 pieces from [Nell Watson’s archive](https://www.nellwatson.com/essays/) with publication dates before 2023. We took one sentence in context from each, then wrote two possible replacements: a platitude and a joke meant to feel bolted on. We showed each candidate separately. All 45 target sentences also appear in an earlier copy of the site. Both editions may contain later edits.

On the 15 essays used for calibration, our invented jokes scored higher for individuality on average than the published lines (0.68 against 0.42). An editor who rewards distinctive phrasing can end up protecting a bad joke. We therefore let two questions trigger review independently. Does the sentence sound like a conclusion that could fit a dozen unrelated pieces? Does the joke depend on a passing detail without sharpening the point? We kept the answers about individuality and contribution visible as reasons to reconsider a cut.

We [fixed the method](VOICE.md) at `9f1e3de` before collecting answers on the other 30 essays. In choosing the cutoffs, we counted a false alarm on a published line twice as heavily as a missed replacement. The table counts each decision once. A correct decision leaves a published line alone or flags a replacement. Every row uses the same Gemini Decision 2 model and the same 90 passages.

| Method | Published lines flagged / 30 | Filler caught / 30 | Jokes caught / 30 | Correct / 90 |
| --- | ---: | ---: | ---: | ---: |
| Raw: would you keep it? (0.50) | 24 | 30 | 14 | 50 |
| Raw: would you keep it? (calibrated, 0.10) | 3 | 19 | 0 | 46 |
| Average of four readings | 0 | 23 | 1 | 54 |
| Weighted average | 1 | 29 | 7 | 65 |
| Separate warnings, both at 0.50 | 2 | 29 | 12 | 69 |
| Watson profile (padding 0.75, joke 0.20) | 2 | 23 | 28 | 79 |
| Follow-up raw: filler or forced joke? (0.50) | 0 | 28 | 12 | 70 |
| Follow-up raw: filler or forced joke? (calibrated, 0.25) | 11 | 30 | 25 | 74 |

**What the comparison supports.** The calibrated question about keeping a sentence missed every inserted joke. We added a more direct question about faults after seeing this result. At 0.50 it spared every published line and caught five more platitudes than the Watson profile. It also missed 18 jokes. Lowering its cutoff to 0.25, chosen on the calibration essays, traded eleven additional false alarms for thirteen more jokes and two more platitudes.

The profile’s lead over that stronger calibrated question was five decisions out of 90. The paired 95% interval for the gain in accuracy runs from −2.22 to 13.33 percentage points. We cannot rule out a reversal. Against the same four readings with both warnings at 0.50, calibration gained ten decisions (11.11 points, interval 1.11 to 21.11). We resampled whole essays 10,000 times. Giving equal weight to retaining originals and detecting replacements, the profile scored 89.2%, compared with 77.5% for the calibrated follow-up.

Both objections to published lines came from the joke check. On 15 additional published sentences chosen for their imagery, bluntness or apparent generality, the profile raised no objections. These came from the same test essays. After scoring, we marked unflagged padding scores of at least 0.50 as `uncertain`. This would bring six missed platitudes and two more published lines to an editor’s attention, plus two of the additional sentences. This exploratory change earns no credit in the table.

Each method needed six batches on the main test. The profile used 43,242 input tokens and 2.23 seconds of summed submission time. The original direct question used 10,518 tokens and 1.89 seconds, the follow-up 11,418 and 1.65 seconds. These single runs exclude calibration and the extra passages.

**Whose taste?** The same assistant selected the passages, wrote the alternatives and designed the questions. The published sentences tell us what Watson once chose to run. We do not know which replacements she would actually reject. These examples test two specific editorial faults. They cannot identify a writer, establish machine authorship or measure how often these faults occur in ordinary drafts.

### How much filler slips through?

“Work itself is being transformed.” We wrote that line for the earlier test. The original profile let it through. It leaves the reader to supply the entire transformation.

We added three questions. Does the line simply announce that something matters or is changing? Would the reader still need to ask “How?” or “So what?” What particular thought, image or expression would disappear if the line went? We chose the cutoffs using all the previous examples. We recovered all seven missed replacements without challenging another published line there.

**A larger test.** We selected 240 more sentences in context from 36 essays, then wrote an alternative for each. The two versions appeared in separate requests. All published targets matched the older site capture. The same assistant selected the passages, wrote the replacements and developed the questions. The [protocol](PADDING.md) records what we fixed before each round. The numbers below count objections. A good result catches many replacements and challenges few published sentences.

| Decision 2 method | Filler caught / 240 | Published flagged / 240 | Filler caught / 80 | Published flagged / 80 |
| --- | ---: | ---: | ---: | ---: |
| Direct question at 0.25 | 239 | 96 | 79 | 37 |
| Direct question at 0.50 | 228 | 51 | 72 | 17 |
| Original Watson profile | 177 | 26 | 43 | 7 |
| Three extra questions, fixed at `c54c522` | 205 | 28 | 50 | 10 |
| With contribution safeguard, fixed at `120d9f1` | 204 | 26 | 50 | 7 |

The first revision caught 28 more replacements and questioned two more published sentences than the original profile. The totals conceal a change of mind: it spared six previously challenged sentences and objected to eight others. It missed 34 replacements the direct question at 0.25 caught. Only two essays were entirely new to the study. On their 23 pairs the first revision caught 22 replacements and challenged two published lines. The direct question caught 23 and challenged six.

**A second chance for a sentence that contributes something.** After examining the 240 pairs, we tried several combinations of the scores. We kept a rule that spares a line when it advances the argument, unless the deletion check finds almost nothing specific to lose. The last row on the left shows the fit to those 240 pairs. Only the last two columns test that change on fresh examples.

For this follow-up we chose 80 further passages from 14 of the same essays and wrote short replacements. The revised profile caught 50, including “The potential efficiencies are considerable.” It missed 30. The original and revised profiles each questioned seven published sentences. Three objections were new and three disappeared. Removing the 25 pairs whose published sentence appeared in earlier context leaves 55 pairs. The revised profile caught 36 replacements and questioned five originals, compared with 29 and five for the original profile.

The best overall accuracy on the follow-up came from the direct question at 0.50: 135 correct decisions out of 160. The revised profile got 123 right and spared ten more published sentences. Its accuracy difference from that direct question was −7.50 percentage points (paired 95% interval: −10.78 to −2.00). Against the original profile the gain was 4.38 points (−3.77 to 13.24). We resampled whole essays 10,000 times. Fourteen essays give limited evidence about other subjects or writers.

**What an editor has to read.** The software shows the direct question’s remaining objections at 0.25 under `disagree`. On the 80 pairs these were 29 replacements and 30 published sentences. On the 240 pairs they were 35 and 70. Reading both lists recovers every direct objection by construction, including every false alarm. Neither method objected to “Founders are quite entitled to ask what is in it for them.” We counted it as filler. A reader might reasonably keep it.

The 480 main cases used 64,437 input tokens for the direct question, 247,908 for the original checks and 133,958 for the extra questions on 306 candidates. With the direct comparison enabled, that is 446,303 tokens across 48 requests. The 160 follow-up cases used 144,734 tokens across 24 requests. Summed submission times were 16.54 and 8.48 seconds respectively. These figures exclude development. The [results](padding-results.json) include each component separately.

### 7. Implications and limitations

**An error in our own documentation.** We used to introduce the batching experiment this way:

> What 1,000× means here. In the reproducible local benchmark, 10,000 individual judge calls became 10 batches with identical decisions.

That heading invited readers to confuse fewer function calls with faster work. The old local checker raised no warning. When we ran the 17 editorial questions in version 0.3.0 with Decision 2, the highest score on the full paragraph was 0.093, rounded to three decimals. The passage contained accurate facts. Its failing was the conclusion a reader could draw from them.

We rewrote the passage around the 589 incomplete records. Given the two versions, the judge preferred the rewrite in both orders. RoRubin still requested review because the numbers had changed. A reader can verify those numbers against the table in section 5. We added the original passage to the regression tests and a separate warning for multipliers. This example informed the new rule, so it cannot demonstrate performance on unseen writing.

Ask one player to win and another to look for trouble. Replay the route that exposed each fault. Record which promises the player had to keep along the way. For prose, include examples where the longer answer is necessary. Ask which decision, fact, sensory detail or emotional beat is lost by deletion. Keep deliberate refrains and dissent within scope for human review.

In the original playtesting and editing exercises, we wrote the faults, training examples and preferred edits with knowledge of the method. There are only four routes through the story. We cannot tell how often these failures occur in shipped games or published writing. The static checker has stronger information than the policies; reporting its discoveries as model discoveries would be misleading. In the original comparison each configuration ran once per batch. We changed the instructions and answer format together, so the results cannot separate their effects from the choice of model. Engine integration smoke tests are separate from the study. This report and its fixtures were developed with generative assistance and have not undergone independent peer review.

### 8. What an independent test would need

Select the material before adjusting the methods. For each genre, use at least three unrelated games. For prose, include different languages, authors and deliberate rhetorical effects. Sometimes the better answer should be longer. Ask readers who will use the material to judge it without knowing which system produced it. Keep disagreements. Give each method the same number of actions, then repeat with the same budget. Vary the order of options and record invalid moves, abstentions and failures.

Count the different faults reproduced in each game and how often the preferred edit loses a required fact. Secondary outcomes: task completion, behavioural diversity, replay drift, false positives on purposeful repetition, review time and cost per independently confirmed defect. Report paired differences and intervals clustered by environment or source document, never by repeated deterministic rollout. Publish model versions, prompt fingerprints and actual metered calls. Use a separate human panel to adjudicate contested trade-offs.

### Reproduction

Run `python -m study.padding --check` to reproduce the [larger filler comparison](padding-results.json). Add `--sources DIRECTORY` to verify the prompts and map each response back to its passage using the [source instructions](PADDING.md).

Run `python -m study.voice --check` to reproduce the [Watson profile results](voice-results.json) from the [scores](voice-scores.jsonl). The [protocol](VOICE.md) explains how to check the published passages, prompts and mapping of [original](voice-observations.jsonl) and [follow-up](voice-challenge.jsonl) responses with `--sources DIRECTORY`.

Run `python -m study.taste --check` to verify the [editorial results](taste-results.json), raw calibration and desk replay from the [draft scores](taste-scores.jsonl) and [recorded responses](taste-observations.jsonl). Add `--sources DIRECTORY` with the [two original archives](TASTE.md) to verify the sample, exact prompts and every test score. No network access is needed for replay.

Run `python -m study.field --check` to recompute the [external comparison](field-results.json) from [item scores](field-scores.jsonl) and [batch records](field-observations.jsonl). To verify every request and its mapping to the original texts, follow the [source instructions](FIELD.md) and add `--sources DIRECTORY` in a study environment with DuckDB 1.4.4. Both checks run offline.

Run `python -m study.focus --check` and `python -m study.connection --check` for the two follow-ups. The [first results](focus-results.json) and [second results](connection-results.json) include errors by task and provider usage. The [first responses](focus-observations.jsonl) and [second responses](connection-observations.jsonl) preserve scores in request order with the digest of each request.

Run `python -m study.meaning --check` to reconstruct the 24 requests, verify the saved answers and reproduce the [results](meaning-results.json). The [paired passages](meaning-pairs.json) and [recorded scores](meaning-observations.jsonl) are public. Replay uses no network.

Run `python -m study.transfer --check` to verify the transfer panel and `python -m study.overhead` to repeat the offline timing test. The frozen plan is in `study/TRANSFER.md`. The synthetic inputs, anonymised ratings, scores and processing code accompany this paper.

Run `python -m study.safety --check` for the eight exercises and `python -m study.safety --timing` for local timings. The source is `study/safety.py`; `study/safety-results.json` retains the answer digests and measurements. The experiments use the original questions in `study/catalog-v1.json`. The software now ships with revised wording in `rorubin/catalog.json`. The ledger, appeal and paired design are public synthetic examples. No private integration data enter the tables.

From the repository root, run `python -m study.run` to generate the tables and `python -m study.run --check` to compare with the recorded observations. Inputs: `study/pairs.json`, `study/preservation.json`, `examples/ferry.json` and `examples/local.json`. The results file includes input fingerprints. Python 3.12 is the reference runtime. The inputs to that first experiment are synthetic.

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
