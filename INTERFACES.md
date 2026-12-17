# How to use RoRubin

## Products

See [the kettle brief](examples/kettle.json) and [the payment button](examples/label.json). Each criterion has a field, an operator, a target value, an optional positive weight and an optional boolean `required`. Supported operations are `eq`, `ge`, `le`, literal `contains` and `amount`. The last compares a single currency token including its symbol exactly; it is a copy check, never accounting validation.

The score is the fraction of criterion weight passed. A required failure blocks selection. Missing or ill-typed observations require review. Only a unique highest eligible score is selected. On a two-way tie, an optional judge can advise if both orders agree (at least .65 versus at most .35). Thresholds are conventions, not calibrated confidence levels. Even a unique leader may be inadequate: use mandatory requirements. The `human_review` list travels with the result.

`panel` takes a list of task strings in `lenses`. It withholds candidate IDs, evaluates each pair of eligible evidence packets in both orders per lens, and reports disagreements. Keep identifying text out of the evidence itself. The `unanimous` field requires a win over every rival under every lens. The original weighted `selection` remains separate. Panel cost grows quadratically; shortlist first.

## Text

### Review a draft

```sh
rorubin lint examples/editorial.txt
rorubin reader examples/reader.json
rorubin reader examples/reader.json --cache runs/reader
```

`lint` gives a line number, the words it flagged and a question to ask. It skips Markdown block quotes, backtick code and URLs. In Python, `rorubin.edit.second_pass(text, protected=[(start, end)])` skips extra passages. Count characters from zero and stop just before `end`. A warning about a multiplier asks you to check the comparison. A useful figure can still trigger it.

`reader` takes [a JSON file](examples/reader.json) with `reader`, `task` and `original`. Add any of these:

* `candidates`: names mapped to alternative drafts. Names stay out of the judge's questions.
* `keep`: exact phrases that must survive. Losing one blocks the rewrite before model review.
* `checks`: claims paired with a Boolean `expected` answer. Include plausible misunderstandings. For example, if a booking page says “before Friday”, ask whether Friday counts. The model sees the claim. RoRubin checks the answer locally.

Without a model you get suggested edits and warnings. With a model the report includes five scores under `problems`. High scores mean the reviewer sees a problem. For example, `abstraction` asks whether the language hides the action. `numerical-theatre` asks whether the reader might confuse fewer calls with a faster or cheaper service.

`checks` shows what the model could infer. Scores of 0.65 or higher count as yes; 0.35 or lower means no. An uncertain or unexpected answer withholds a recommendation. So does a change to a number or a word such as “only”. Inspect `changes` to decide whether the change was deliberate.

`order_check` gives two answers to “Is the first draft better?” The rewrite goes first, then the original. Only a clear yes followed by a clear no favours the rewrite. The reverse favours the original. Other combinations give `abstain`. These scores describe the model. Test important instructions with the people who will follow them.

### Supply your own generator

```python
from rorubin.reader import review

def try_edits(generator, judge):
    return review(
        original="Prior to boarding, show your ticket.",
        reader="A passenger",
        task="Find out when to show a ticket.",
        generate=lambda brief, text: generator.drafts(brief, text),
        judge=judge,
        checks=[{"claim": "Show the ticket after boarding.", "expected": False}],
    )
```

Your callback returns a sequence of strings. It replaces the built-in phrase edits. You can also pass named `candidates` alongside it. Your generator and judge may send text or incur charges. Review their settings before you call them.

### Other writing commands

Use `revise` to check finished alternatives against [a brief](examples/revisions.json). The optional model compares only drafts that pass the local checks. Use `critique` for a longer document. It splits paragraphs at blank lines. It asks whether each paragraph could be cut, makes an unsupported promise or says something so general it could appear anywhere.

`critique --deep` adds 14 checks for writing habits and five questions about the reader. Existing scores stay in `signals`; the new five appear in `reader`. The model sees the entire draft, including quotes and code, once per batch. Local `reader_warnings` stay visible even when the model misses the problem.

For a test of specific choices use `reader`. Ask about both the rule and the likely mistake. If a passage says nothing about entry, the model may answer “no” to “Can a non-member enter?” simply because it has no evidence. Also ask “Does the text explicitly restrict entry to members?”

### Editorial taste

Run `rorubin taste study/taste-desk.json --cache runs/taste`. The [input file](study/taste-desk.json) is a list. Give each entry a `kind` of `joke` or `prose`, a `context` and the proposed `text`. For a joke, supply the setup or original headline. For prose, supply the brief or reference facts. In Python call `rorubin.taste.assess(items, judge)`.

* **Joke.** Would a reader smile? Can they picture the surprise immediately? The average of those two scores sets the verdict. A third question asks if the joke sounds forced. It objects too often to use as a veto. `forced_review` requires both a weak overall score and a forced score of at least 0.50.
* **Prose.** Can the piece stand alone? Does it convey the point? Does it sound stitched together? The score averages the first two answers and one minus the third. An accurate brief matters here. A lyrical aside can fail as a news digest.

Below 0.50 the result is `review`. Otherwise it is `no-signal`. Each result includes the text, scores, questions for the editor and whether the individual checks split. A question can appear on an unflagged item. These scores are judgements, not probabilities of publication. The [external tests](study/TASTE.md) cover edited headlines and generated news summaries.

For a more selective read, try `--bar 0.70` or `bar=0.70` in Python. Raising the bar sends more drafts to review. It reuses the same cached decisions. The published comparisons use 0.50.

#### Watson essay profile

Run `rorubin taste examples/essay.json --voice watson --cache runs/watson` or call `rorubin.voice.review_essay(items, judge)`. Put the preceding passage in `context` and one proposed next sentence in `text`. Use the [same three fields](examples/essay.json) for every item. The judge sees neither `kind` nor the profile name. Omit `--bar`. With a file cache, submit each requested batch and rerun until you get the report.

* Read `review` first. Check `triggers` for padding or a detachable joke, then `counterevidence` for a reason to keep the line.
* Read `disagree` to see the remaining objections from the direct question. The profile found insufficient evidence to recommend a cut. `direct.flag` records every direct objection, including those already in `review`.
* `uncertain` means neither objected, but the first padding score reached 0.50. Everything else gets `no-signal`. Nothing is rewritten or deleted.

The first four questions cover contribution, individuality, padding and jokes. A joke score of 0.20 triggers review. When padding reaches 0.30 and individuality is below 0.50, three more questions check for hollow claims, stock phrasing and specific details worth keeping. The [study](study/PADDING.md) gives the exact decision rule. The cutoffs come from Gemini Decision 2. Recheck them before changing judges.

The direct question runs once per distinct passage in a separate batch. In Python, `crosscheck=False` skips it and disables `disagree`. For the original four questions and verdicts, use `--voice watson-classic` or `rorubin.voice.review(items, judge)`.

### The B\*llocks Test

The [batch instructions](README.md#use-gemini-decision-2) explain how to inspect requests, submit them and read the results. To use a different service, add `--provider` and a versioned name and follow the [adapter instructions](#bring-your-own-decision-api).

#### Read a draft with fewer interruptions

Run `rorubin bollocks draft.txt --focus --cache runs/focus`. Blank lines separate paragraphs. The judge sees up to 500 characters from the preceding three paragraphs. It scores five questions together. In Python, use `rorubin.bollocks.review(text, judge, focus=True)`. For unrelated passages, call `rorubin.focus.focused(passages, judge, independent=True)`.

A logical objection can trigger review on its own. A complaint about a joke or a general objection must also pass a second test: would explaining the line expose an unsupported leap? The usual cutoff is 0.50. Evidence of wordplay (at least 0.40) can override the general objection when the forced-joke score is below 0.50 and the logic score is below 0.35. The `wordplay` status means the model found a possible defence. Check it yourself. In our [first trial](study/focus-results.json), 14 of the 61 passages it protected were intended faults.

#### Check a particular punchline or conclusion

Run `rorubin bollocks examples/lines.json --lines --cache runs/lines`. The [input](examples/lines.json) is a list of objects. Give each a `setup`, a `line` and a `purpose` of `joke` or `argument`. Choose `argument` only for a conclusion that should follow from those premises. A story can legitimately introduce a new fact. In Python, use `rorubin.connection.audit_lines(items, judge)`.

The report quotes each item and the three questions. High `gap` and `repair` scores count against the line. High `fit` counts in its favour. The median of gap, 1 minus fit, and repair sets the status: `review` at 0.50, `uncertain` from 0.35 up to 0.50, otherwise `no-signal`. When `split` is true, inspect the dissenting answer. All three come from the same model. These scores do not measure how funny a joke is. Use `--defences` only with paragraph input.

#### Check a citation or a riddle

Start with `rorubin bollocks examples/lines.json --direct-fit --cache runs/direct`. This reproduces the positive raw question from the [external comparison](study/PAPER.md#when-the-answer-is-in-the-book). It asks whether the evidence supports the claim or whether the punchline makes sense. Scores below 0.50 trigger review. In Python use `audit_lines(items, judge, direct_fit=True)`.

Run `rorubin bollocks examples/sources.json --grounded --cache runs/sources`. Use the same input fields as `--lines`. In Python call `audit_lines(items, judge, grounded=True)`. This mode asks one question per distinct item.

For `argument`, put the source passage in `setup` and the claim in `line`. A source can lend support without proving every detail. A fit score below 0.20 triggers review. From 0.20 to below 0.50 the result is uncertain. At 0.50 or above the check raises no objection. It cannot tell you whether a source is trustworthy. Keep `--lines` for conclusions that must follow.

For `joke`, put the riddle in `setup` and the answer in `line`. The question allows puns, shared traits and old idioms. Fit below 0.50 triggers review. We chose these cutoffs using [development examples](study/FIELD.md) with Gemini Decision 2. Scores are provider-specific; test the cutoffs again when you change models.

#### Run the original eight checks

Run `rorubin bollocks draft.txt --cache runs/meaning`. This remains the default for existing scripts.

First RoRubin asks eight questions about each paragraph in context. It also asks one broad question about the paragraph on its own. A line such as “Arrives today” may look fine until you see the delivery estimate it replaced.

| Check | What to ask the writer |
| --- | --- |
| Semantic coherence | Can both claims be true at once? |
| Missing inference | What else would have to be true for that conclusion to follow? |
| Earned wit | How does the setup lead to the punchline? |
| Metaphor integrity | Which property do the two things actually share? |
| Counterfeit insight | What did we learn beyond the premise? |
| Specificity laundering | What did that impressive number measure? |
| Paraphrase survival | Is there a thought left when you put it plainly? |
| Reader embarrassment | Which claim would you have to retract if a reader asked for evidence? |

The eight checks see the last 600 characters of up to three preceding paragraphs and the first 240 of the next. A long-range callback may need a reader. Each result gives the paragraph, scores and questions worth revisiting. If both the highest specific score and the direct score reach 0.50, the status is `review`. If only one does, it is `disagree`. Otherwise a score of at least 0.35 gives `uncertain`. Lower scores give `no-signal`. None authorises deletion.

#### Make a sentence defend itself

Try `rorubin bollocks examples/bollocks.txt --defences examples/defences.json --cache runs/meaning`. For any paragraph, even one the screen missed, supply its number starting at 1, its exact trimmed text, the literal reading, the intended point, the assumption connecting them and a plain replacement. See the [example](examples/defences.json). Rerun after answering the first requests to get the comparison requests.

The judge checks the reading, the connection, whether the assumption holds and whether the rewrite is faithful. Any support score below 0.65 calls for review. Separately, it compares the original with the rewrite and with deletion in both orders for coherence, information, humour and voice. The alternative must score at least 0.65 when first and at most 0.35 when second to win. Reverse those limits for an original win. Otherwise the result is `abstain`. A fluent rewrite can still misrepresent the author. Inspect the support scores before using a preference.

In Python, `rorubin.bollocks.review(text, judge, generate=writer, second_judge=critic)` calls your generator as `writer(paragraphs, rows)`. Return the same mapping as the JSON example. The second judge can use a different model family. By default the first judge handles both stages. A generator sees the draft and the scores; a second judge sees the selected passages, readings and up to two paragraphs on either side. Use only services cleared for the text. No generator is bundled.

## Translation

```sh
rorubin translate examples/french.json
rorubin translate examples/french.json --cache runs/fr
```

Set `from` and `to` to language tags. Supply `segments` with unique string `id`, `source`, `target` and optional `context` such as “railway timetable” or “dialogue between siblings”. Add exact names in a segment's `keep` list. Use `verbatim: true` for intentionally identical strings. A top-level `glossary` maps source terms to lists of acceptable translations.

Offline checks look for changes to quantities, common unit symbols, markup, placeholders, protected strings and terminology, plus inconsistent versions in the same context. A small restriction lexicon covers en, fr, es, de, it, pt, ja, zh and ar. Two narrower checks flag English prohibitions rendered as absence of obligation in French and exclusive age limits rendered as inclusive in Japanese. None of these rules constitutes full language support. Inflection, local number conventions, written-out numbers, unit conversions, legitimate directional marks and special template syntax need review.

With a judge, each nonempty candidate receives separate meaning, coverage and register scores, except for explicitly unchanged verbatim segments. Scores at or above 0.65 prompt review. This is a triage setting. `no-signal` leaves the translation unverified. Use `--fail` to exit 1 on any review item. Original files are never changed.

## Bring your own decision API

The commands `reader`, `critique`, `bollocks`, `panel`, `rank`, `revise`, `play` and `translate` accept a portable adapter. Give each model, version and scoring configuration a distinct provider name. Adapt the service's output to **one yes score per question ID**. A yes can indicate a desirable move or a defect. Preserve that direction. A service returning ranked lists, free text or uncalibrated logits needs a meaningful conversion before use.

### In process

Pass a `DecisionAPI` as the library's `judge`. The following example expects your own client with a `score` method accepting shared context and an ID-to-question mapping. Replace its call and response mapping to match your service. An in-process adapter calls your client directly, so use only cleared material.

```python
from rorubin.providers import DecisionAPI
from rorubin.judge import critique

def review_draft(client, draft):
    def decide(batch):
        return client.score(context=batch["context"], questions=batch["questions"])

    judge = DecisionAPI("house-editor:v3", decide, max_questions=64, max_bytes=48000)
    return critique(draft, judge, deep=True)
```

### From any language

```sh
rorubin critique examples/editorial.txt --deep --provider house-editor:v3 \
  --max-questions 64 --max-bytes 48000 --cache runs/house
```

The command exits 2 and prepares every missing request. The provider name identifies an adapter; it never routes text to a URL. For each reviewed file, submit its context and questions via your chosen client. Save the result beside the request, replacing `.request` with `.answer`, then rerun the same command. Example shapes:

```json
{"provider":"house-editor:v3","context":"Shared rubric and draft","questions":{"q0":"Does the reply dismiss evidence?","q1":"Does it acknowledge uncertainty?"}}
```

```json
{"sha256":"<SHA-256 of the exact request bytes>","scores":{"q1":true,"q0":0.08}}
```

The [JavaScript bridge](examples/decide.mjs) takes a reviewed path, approved digest, expected provider and an asynchronous callback returning records shaped like `{id, score}`. It checks IDs before writing. Answers can arrive in any order. Missing, extra or duplicate file keys, wrong digests and scores outside [0,1] are errors. Reject duplicate IDs in your own client before constructing a dictionary. Hashes bind the files together; they do not prove who supplied the answers.

Limits refer to the portable JSON envelope. Reserve room for your provider's request wrapper and enforce its token limits in the adapter. Set `max_questions=1` for single-question APIs. Use the [contract tests](tests/test_decisions.py) to check ordering, error handling and how duplicate questions share an answer before comparing providers. Thresholds need validation for each model and task.

## Judges

```sh
rorubin panel examples/kettle.json --cache runs/kettle
rorubin critique examples/drafts.txt --cache runs/prose
```

The command prepares missing request files together and exits 2 with their paths. Read each before sending. The digest identifies the exact file you reviewed. For an authorised Cloud project with Vertex AI enabled, set up Application Default Credentials and install the optional dependencies in your environment:

```sh
python -m pip install google-auth requests
python -m rorubin.vertex "runs/kettle/$DIGEST.request" --project "$PROJECT" --sha256 "$DIGEST"
rorubin panel examples/kettle.json --cache runs/kettle
```

Set `DIGEST` to the filename without `.request` and `PROJECT` to your authorised Google Cloud project ID. The explicit submission may incur charges. There is no paid fallback, quota discovery or automatic retry. The endpoint is a preview interface. The sender does not validate credits. The cache is a private record of requests and responses. Provider prompt-cache hits are separate and unverified. Do not trust third-party caches.

### Batch planning

If 30 people ask exactly the same question about the same text, RoRubin asks it once and returns the answer to all 30. To measure how often a model changes its mind, submit independent requests instead.

RoRubin groups questions that share a document. It counts the bytes in the encoded JSON, including question IDs and escaped characters. The defaults are 198,000 bytes and 1,000 questions per request. If one question and its document exceed the limit, split the document yourself. Answers can arrive in any order. RoRubin matches them by ID.

Preview the number and size of requests with `rorubin.batch.stats(prompts, context)`. Translation reports include this preview. Changing which questions share a batch can change scores. [See the measured differences](study/VALIDATION.md).

For compatibility with the original Gemini-shaped interface, pass a plain function as `judge` to the library. It receives a dictionary with `input` and `questions` keyed by ID, each with `instructions`. Return a mapping from the same IDs to `{"noul": 0.8}` style records. Scores must be finite numbers in [0,1]. A score answers the specific question, so high can mean a defect or a desirable action. Check task direction. The local token model is intended only for action labels. Its example training set has four samples and ignores persona goals.

## Games and other interactive products

```sh
mkdir -p runs
rorubin play examples/ferry.json --random --seeds 12 > runs/paths.json
rorubin replay examples/ferry.json runs/paths.json
rorubin play examples/ferry.json --local examples/local.json > runs/local.json
python -c 'import json; print(json.dumps(json.load(open("runs/paths.json"))["traces"][0]))' > runs/one.json
rorubin test runs/one.json > runs/test_recorded.py
PYTHONPATH=examples python -m unittest discover -s runs
```

The generated test imports your trusted `adapter.factory` and checks the recorded sequence against the **current** implementation. Select traces that represent intended behaviour before freezing them. A bug trace is a reproduction, not an acceptance test until its expected outcome is corrected. Replay compares all supplied observations; unobserved state can drift. At the first difference, the report lists the moves needed to reproduce it. The graph search checks shorter routes first and stops after 20,000 distinct combinations of state and history.

A game factory returns a fresh object with `reset(seed)`, `observe()` and `act(action_id)`. Observations use string `state`, optional `text`, `actions` mapping IDs to labels and optional terminal `end` such as `win` or `loss`. The first-listed policy uses insertion order. Random policy seeds are shared across profiles for comparison. Only a goal-conditioned judge interprets personality text. For that mode supply `--cache runs/judge --profiles profiles.json` where the file maps profile names to goals. The judge receives scene text, action labels, a short action history and the goal. Missing observations, illegal actions and unexpected terminal choices fail the run. The step limit is reported separately from successful completion.

Graph nodes may include `learn`, `forget`, `requires`, `promise` and `fulfil` lists. A fact and its `!`-prefixed negation are contradictory. Requirements are checked on entry. Distinguish characters by naming facts, e.g. `pilot:address`. A repeated destination is a review signal. The checker has no implicit language understanding. Use [the ferry](examples/ferry.json) as a deliberately failing control.

### Engine probes

Run only trusted local projects and binaries. These probes execute actual engine scripts, with dummy audio and headless video, no desktop input, and a fresh temporary session for each action prefix. They execute cooperative logic rather than visual clicks. Engines may create ordinary project caches. Keep production saves separate; a temporary directory is not a sandbox. Use a bounded test project that exits after writing its state.

```sh
python examples/probe.py godot /absolute/path/to/godot
python examples/probe.py renpy /absolute/path/to/renpy.sh
```

The adapter passes `RORUBIN_SESSION` and `RORUBIN_SEED`. A cooperating project reads the move list in `input.json`, executes it, writes `state.json` and exits. See [Godot](examples/godot/signal.gd) and [Ren'Py](examples/renpy/game/script.rpy). Tested on macOS with Godot 4.7.2 and Ren'Py 8.6.2. Long playthroughs should use a persistent adapter through the Python interface to avoid repeated startup.

### Visual and accessibility evidence

`rorubin compare old.json new.json` takes two **individual** traces with matching seeds and moves. Attach a rectangular 8-bit grayscale matrix as `frame` to each aligned observation. The result reports changed pixels, mean absolute error and changed state fields. It does not decide whether a changed image is an improvement. `rorubin access controls.json` accepts a list of objects with name, interactive, keyboard, clipped, optional large flag, and optional fg/bg RGB triples. Contrast screening uses 4.5:1 or 3:1 for declared large text. It cannot verify keyboard navigation or certify accessibility without runtime evidence.

Use `--fail` with lint, audit, access or compare for a nonzero exit on findings. Keep editorial signals advisory until calibrated with the intended audience.
