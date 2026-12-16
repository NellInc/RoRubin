# RoRubin

**Which word can you afford to lose?**

> Your parcel **may** arrive by 17:00 **unless the ferry is cancelled**.

A generator offers “Arrives today.” A word counter approves. The person waiting for the parcel deserved to know about the ferry.

RoRubin is a Python toolkit for checking proposals against evidence, comparing drafts without rewarding omissions, and replaying product journeys. Use it after a generator, between two builds, or on something you made by hand. It is named in appreciation of record producer Rick Rubin's [account of judgement and taste](https://www.cbsnews.com/news/rick-rubin-60-minutes-transcript-2023-05-28/). Independent project, no affiliation or endorsement.

[Working paper](study/PAPER.md) · [Offline results](study/results.json) · [Model observations](study/observations.json) · [Interfaces](INTERFACES.md)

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

### Editorial scope

The built-in rules cover English. They flag verbal padding, unearned absolutes, stock openings, repetition, low-information restatement and overloaded sentences. They never rewrite the source. A repeated line can be the point of a poem. Protect deliberate passages and check context. There is **no inference of machine authorship**. There is no defensible universal “slop percentage”.

### Translation review

“Only members may enter” became “Los socios pueden entrar.” The Spanish sentence reads naturally. Someone has just opened the door to non-members.

In a synthetic test across eight target languages, Decision 2 picked the intended version of all 24 translations in both orders. Asked to find errors without a side-by-side alternative, it missed that very omission. RoRubin now also checks for lost restrictions locally. The [French example](examples/french.json) covers a false friend, a changed obligation, a corrupted reminder, an idiom and local number formatting. Run it offline first. Add [three semantic checks per segment](INTERFACES.md#translation) with a reviewed batch.

### A small experiment

In our synthetic story, the local classifier completed the intended journey in all 72 runs and missed both planted faults. Random exploration exposed both under every starting order. The editing rules were much better at familiar padding than novel paraphrases. [Read the design, negative results and limitations](study/PAPER.md) before treating any score as predictive.

```sh
python -m unittest discover -s tests
python -m study.run --check
python -m study.score --check
```

## Optional model judgement

A provider is a callable accepting a batch and returning scores by question ID. The built-in offline policy learns from labelled action text. The optional Vertex sender uses Gemini Decision 2. No network call occurs during normal analysis. Requests can contain **entire drafts, product measurements or game labels**. Review them before sending and keep caches private. [Provider workflow](INTERFACES.md#judges).

The included game examples are original miniature scenarios. No commercial game data, private project adapters, account configuration, saves or customer records are needed. The manual GitHub Actions workflow runs offline checks after installation.

## Licence

[MIT](LICENSE) covers the software, examples, fixtures and software documentation. The [research article](study/PAPER.md) is excluded. All rights in the article reserved.
