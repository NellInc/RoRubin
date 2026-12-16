# RoRubin

> Only members may enter.<br>
> Los socios pueden entrar.

The Spanish says members may enter. What about everybody else?

Gemini Decision 2 overlooked the missing restriction when we gave it the Spanish sentence on its own with the English original. When we offered two translations, it picked the right one whichever came first.

**RoRubin checks what changed between versions.** Give it a draft and a rewrite, a translation and its source, or two runs of a game. It shows what disappeared, which choices changed and what still needs someone to check.

## Try it offline

From a checkout, with Python 3.10 or later:

```sh
python -m pip install .
rorubin reader examples/reader.json
```

A volunteer has to decide who can enter through a side door. One rewrite says to check membership cards but drops the word *only*. Look for `lost-condition` in the output. RoRubin marks it for review and shows which word disappeared. It also suggests replacing “Prior to” with “Before”.

| To check… | Run |
| --- | --- |
| Where a writer dodges an objection | `rorubin lint examples/editorial.txt` |
| Whether an edit turned a possibility into a promise | `rorubin revise examples/revisions.json` |
| A French translation, including numbers and names | `rorubin translate examples/french.json` |
| Which kettle meets the buyer's requirements | `rorubin rank examples/kettle.json` |
| Whether a character knows something too soon | `rorubin audit examples/ferry.json` |
| Whether someone shared a document after permission was withdrawn | `rorubin lab ledger examples/mandate.json` |

## Can someone act on the instructions?

When a test went missing, RoRubin used to tell the reviewer:

> Reconcile the input manifest against dispositions.

Here is what we meant:

> Check each scheduled case against the results. List any case with no recorded outcome. Count an explicit decision to skip a case as an outcome.

Tell RoRubin **who will read the text** and **what they have to do**. Give it a few things the reader should understand, including plausible mistakes. For the [side door example](examples/reader.json), one is “A non-member can enter through the side door.” The expected answer stays on your machine.

With a decision model, RoRubin checks whether the reader can explain the point, see why it matters, identify who does what, interpret the numbers and follow the instructions. It asks the model to answer your checks from each draft. It then compares each eligible rewrite with the original in both orders. If the winner changes, RoRubin abstains.

You can supply drafts from a writer or generator. The built-in editor suggests a few simple changes on its own. [How to compare drafts and interpret the results](INTERFACES.md#text).

## Run your first Decisions API batch

The offline tools can spot a missing number. A model can also ask whether a translator has mistaken a library for a bookshop. Try [these French examples](examples/french.json) with [Gemini Decision 2](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/) or [connect another decision API](INTERFACES.md#bring-your-own-decision-api).

For Gemini, use a Google Cloud project with Vertex AI enabled and Application Default Credentials. In your Python environment:

```sh
python -m pip install google-auth requests
rorubin translate examples/french.json --cache runs/fr
```

The command writes a request and exits with code 2 until you provide the answer. Read the file first. Requests can contain an entire draft. Set `DIGEST` to the filename without `.request` and `PROJECT` to your authorised project ID.

**The next command sends the file to Google and may incur charges.** The last command reads the saved answers.

```sh
python -m rorubin.vertex "runs/fr/$DIGEST.request" --project "$PROJECT" --sha256 "$DIGEST"
rorubin translate examples/french.json --cache runs/fr
```

To run the same process on writing, start with `rorubin reader examples/reader.json --cache runs/reader`. For paragraph-by-paragraph criticism, use `rorubin critique examples/editorial.txt --deep --cache runs/editor`. Review and submit each request in the directory you chose. Keep the files private.

## What the tests taught us

**A winning playthrough can miss every bug.** In our ferry story, one player won all 72 times by following the same route. It never boarded without learning the address or left a promised letter unanswered. A player choosing at random exposed both faults under every starting order. [Run and replay the game](INTERFACES.md#games-and-other-interactive-products).

**A failed action can still break an agreement.** Someone withdrew permission to share a document. The sender tried anyway, failed, then claimed success. RoRubin reports the attempt and the false claim separately. [Check consent, promises and appeals](SAFETY_LAB.md).

**Changing the question changed which mistake the model made.** Decision 2 got 131 of 132 examples right with our instructions and 131 with a shorter question. Only the short question treated three independent interviews as duplicate evidence. Only our version flagged a desk that kept a package after permission to send it was withdrawn. [Compare models, errors and costs](study/VALIDATION.md).

**What batching saves.** We checked 10,000 sample records for missing results. Checking them in groups of 1,000 found the same 589 problems as checking them one at a time. When we changed ten records, RoRubin reused the other 9,990 answers. This was a local test. For online requests, [we measured time and counted the tokens separately](study/VALIDATION.md#performance-and-price).

## Research and licence

[Working paper](study/PAPER.md) · [Reproduce the results](study/VALIDATION.md#reproduce) · [Command and API reference](INTERFACES.md) · [Safety Lab](SAFETY_LAB.md)

Run `python -m study.self_review` from a checkout to see what RoRubin flags in its own documentation, help text and review questions.

RoRubin takes its name from record producer Rick Rubin's [account of judgement and taste](https://www.cbsnews.com/news/rick-rubin-60-minutes-transcript-2023-05-28/). He has no affiliation with the project.

The [MIT licence](LICENSE) covers the software, examples, fixtures and software documentation. The [research article](study/PAPER.md) is separate. All rights in the article reserved.
