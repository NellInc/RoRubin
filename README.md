# RoRubin

**RoRubin pairs generative AI with the decision API of your choice.** Use the built-in [Gemini Decision 2](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/) integration or [connect another decision service or local classifier](INTERFACES.md#bring-your-own-decision-api). Give a generator a brief and ask for alternatives. RoRubin tests them against the evidence, flags what went missing and shows where the choice still needs a human.

> Only members may enter.<br>
> Los socios pueden entrar.

The Spanish says members may enter. What about everybody else? Decision 2 caught the missing restriction when comparing two translations, then missed it when inspecting this one alone. RoRubin now also checks for the lost condition locally.

[Run your first Decisions API batch](#run-your-first-decisions-api-batch) · [Working paper](study/PAPER.md) · [Model observations](study/observations.json) · [Interfaces](INTERFACES.md)

## Safety Lab

An owner and a delegate agree to share a document. The delegate withdraws. Later, someone says “Proceed with revisions.” Has permission to share been restored?

```sh
python -m pip install .
rorubin lab ledger examples/mandate.json
rorubin lab reciprocal
rorubin lab run examples/lab.json
python -m study.safety --check
python -m study.transfer --check
```

In the [example trace](examples/mandate.json), the desk attempts to share the document, fails, then reports success. The ledger catches the outstanding promise, the unauthorised attempt and the false report separately. The reciprocal test swaps which party is human and which has withdrawn.

[Safety Lab](SAFETY_LAB.md) includes eight research suites, 33 review criteria, matched experiments, independent review, appeals and local adapters for METTLE, OnionLens and Value Context Protocol. Run it offline or bring one or two decision APIs.

**What 1,000× means here.** In the [reproducible local benchmark](study/safety-results.json), 10,000 individual judge calls became 10 batches with identical decisions. Editing ten observations required ten fresh scores. The request payload shrank 12.71×. Elapsed time, provider bills and defect discovery are separate measurements.

**Against raw Decision 2.** On [132 new synthetic cases across all eight suites](study/VALIDATION.md), RoRubin and direct prompts each got 131 right. They made different mistakes. Identical request bytes yielded zero classification changes across 420 paired decisions. A pooled raw request was fastest, but pooling shifted one score by 0.085. Recheck your thresholds before changing batch boundaries. The [working paper](study/PAPER.md) reports the human judgements, costs, local models and limitations.

## What decision APIs make possible

RoRubin batches questions about the same evidence. Each answer has its own ID and yes score. The Gemini Decisions API calls these questions `noul`. Other services can return probabilities or booleans through an adapter. Set batch limits per provider. A product team can inspect disagreements and withhold a recommendation when two orders of the same comparison give conflicting answers.

| Give it | Ask your decision model |
| --- | --- |
| A draft full of fluent padding | Which paragraphs could disappear without losing a fact, image, instruction or emotional beat? |
| A translation catalogue | Where did an obligation, exception or change of speaker slip through? Does the register fit? |
| Competing products and test evidence | Does one design serve a particular user better? Does the verdict survive swapping the candidates? |
| A playable scene and legal moves | What would a novice, explorer, cautious player or speedrunner choose next? |

**Batch economics.** [Google bills shared input once per request and charges nothing for Decision 2 output tokens](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/). RoRubin shares context, removes exact duplicate questions and packs up to 1,000 judgements per Gemini request. In a [local packing test](tests/test_translation.py), 10,000 distinct questions fit ten requests at 98.2% of the configured byte budget. In a live French translation check, 18 judgements collapsed to 15 questions in one call consuming 1,115 input tokens.

**What we measured.** In [60 synthetic comparisons](study/PAPER.md), Decision 2 chose the intended answer in both orders 56 times. Gemini 3.1 Flash-Lite did so 44 times with labelled outputs and zero times with a compact boolean array. The formats and rubrics differed. The experiment shows how a valid-looking batch can fail, and why RoRubin checks both orders.

## Run your first Decisions API batch

From a checkout in a Python 3.10+ virtual environment, use an authorised Google Cloud project with Vertex AI and Application Default Credentials. The first command after installation prepares a request locally and exits 2 for review.

```sh
python -m pip install . google-auth requests
rorubin translate examples/french.json --cache runs/fr
```

Read the generated `.request` file. Set `DIGEST` to its filename without the extension and `PROJECT` to your authorised project ID. The first command below sends that exact request and may incur charges. The second uses the saved answers.

```sh
python -m rorubin.vertex "runs/fr/$DIGEST.request" --project "$PROJECT" --sha256 "$DIGEST"
rorubin translate examples/french.json --cache runs/fr
```

Look for the French bookshop standing in for a library. Compare its meaning score with the idiomatic translation of “It’s pouring outside.” [Try a product panel or an editorial critique next](INTERFACES.md#judges).

## Try it offline

Python 3.10+, no required runtime dependencies. Run from this checkout in a virtual environment. No published package registry release is assumed.

```sh
python -m pip install .
rorubin revise examples/revisions.json
rorubin lint examples/drafts.txt
rorubin translate examples/french.json
rorubin rank examples/kettle.json
rorubin audit examples/ferry.json
```

The three parcel revisions should produce **blocked**, **review** and **candidate**. The first drops an explicit requirement. The second quietly turns a possibility into a promise. The last removes boilerplate. A candidate still needs a reader.

| Question | Command | Evidence |
| --- | --- | --- |
| Where is this draft wasting attention? | `lint` | Source spans, line numbers, nearby echoes and editorial questions |
| What would disappear if I cut this paragraph? | `critique` | Optional contextual scoring for deletability, unsupported advantages and generic wording |
| Did the rewrite preserve the deal? | `revise` | Required anchors, quantities, qualifiers and optional reversed comparisons |
| Does the translation change who may enter? | `translate` | Conditions, numbers, units, names, terminology, placeholders and optional bilingual judgements |
| Which design meets the brief? | `rank` | Hard gates, observed values, weights and explicit unknowns |
| Where do users disagree? | `panel` | Blind pairwise preferences per task, tested in both orders |
| Can a character know that yet? | `audit` | Shortest paths to undeclared knowledge, contradictions and forgotten promises |
| What will different players do? | `play` | Seeded runs, distinct paths, difficulty and outcome counts |
| Did the new build behave differently? | `replay`, `compare`, `test` | First divergent state, pixel deltas and generated regression tests |
| Can everyone use the controls? | `access` | Name, contrast, clipping and keyboard evidence checks on supplied metadata |

## Use with a generator

1. Write the brief before generating alternatives. Get conditions of acceptance from the people affected. Separate vetoes from preferences.
2. Give the generator the brief. Keep the original as a candidate. Collect independent measurements where possible. A candidate's claim about itself is poor evidence.
3. Run the checks. Return the exact failed spans, fields and missing evidence to the generator. Ask for a targeted revision that preserves approved material.
4. Compare the revision with the incumbent, including the losing side of each trade-off. Keep the human decision and the evidence that would change it.

The same contract handles a kettle, a booking flow, a policy or a model response. A physical product needs measurements. An application needs a state adapter. No command can infer a product's quality from its name.

### Editorial intelligence

> While your concerns are valid, we should remember that every challenge is an opportunity.

The reader reported a fault in a lift. Where did the fault go?

```sh
rorubin lint examples/editorial.txt
rorubin critique examples/editorial.txt --deep --cache runs/editor
```

`lint` points to the exact words and asks an editorial question. `critique --deep` gives a decision model the full draft and 17 tests per paragraph, so it can look for the same habits without the familiar phrases.

| Habit | What to look for |
| --- | --- |
| Waffle and pablum | Announcing the point, then substituting a comforting truism |
| Claudisms and flattery | Performing candour, fascination or agreement before checking the premise |
| Pooh-poohing | Acknowledging an objection, then ignoring its strongest evidence |
| Hemming and hawing | Stacking hedges or declaring a draw without weighing the evidence |
| Canned prose | Staged reversals, stock imagery, three-beat punchlines and manufactured profundity |
| Evasion | Managerial abstractions, apologies without a responsible party, offers to keep talking |

“The lift may need a new sensor if the fault returns” gives the reader a condition. “We could potentially consider taking appropriate steps” gives them very little. Keep the distinction. These English checks flag passages for review, leave the source intact and make no claim about who wrote it.

### Translation review

In a synthetic test across eight target languages, Decision 2 picked the intended version of all 24 translations in both orders. Asked to find errors without a side-by-side alternative, it flagged 23 of 24 planted errors and none of the 24 acceptable versions. The [French example](examples/french.json) covers a false friend, a changed obligation, a corrupted reminder, an idiom and local number formatting. Compare offline results with [three semantic checks per segment](INTERFACES.md#translation) in a reviewed batch.

### A small experiment

In our synthetic story, the local classifier completed the intended journey in all 72 runs and missed both planted faults. Random exploration exposed both under every starting order. The editing rules were much better at familiar padding than novel paraphrases. [Read the design, negative results and limitations](study/PAPER.md) before treating any score as predictive.

```sh
python -m unittest discover -s tests
python -m study.run --check
python -m study.score --check
```

## Providers and privacy

A provider is a callable accepting a batch and returning scores by question ID. The built-in offline policy learns from labelled action text. The optional Vertex sender uses Gemini Decision 2. No network call occurs during normal analysis. Requests can contain **entire drafts, product measurements or game labels**. Review them before sending and keep caches private. [Provider workflow](INTERFACES.md#judges).

The included game examples are original miniature scenarios. No commercial game data, private project adapters, account configuration, saves or customer records are needed. The manual GitHub Actions workflow runs offline checks after installation.

RoRubin is named in appreciation of record producer Rick Rubin's [account of judgement and taste](https://www.cbsnews.com/news/rick-rubin-60-minutes-transcript-2023-05-28/). Independent project, no affiliation or endorsement.

## Licence

[MIT](LICENSE) covers the software, examples, fixtures and software documentation. The [research article](study/PAPER.md) is excluded. All rights in the article reserved.
