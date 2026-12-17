# RoRubin

**Autonomous game playtesting and AI desloppification.** Run both offline or batch decisions with [Gemini Decision 2](#use-gemini-decision-2) or [your own decision API](INTERFACES.md#bring-your-own-decision-api).

**Our automated playtester won 72 games out of 72.** It missed both bugs we planted. It always read the letter, posted a reply and caught the ferry. Players choosing at random found both bugs under [all six arrangements of the opening menu](study/PAPER.md).

**Ask an editor to shorten this:**

> It is important to note that your parcel may arrive by 17:00 unless the ferry is cancelled.

The two-word version:

> Arrives today.

The ferry can still be cancelled. You’ve just promised delivery anyway.

## Try both offline

From the repository root, in a Python 3.10 or later virtual environment:

```sh
python -m pip install .
rorubin audit examples/ferry.json
rorubin revise examples/revisions.json
```

### Playtest the ferry

The [game](examples/ferry.json) tells RoRubin which choices teach the player a fact or commit them to a promise. The audit finds the shortest route to each fault. Both of these count as wins:

| Move | What breaks |
| --- | --- |
| `board` | The captain asks for an address you could only have learnt from the unread letter. |
| `read`, then `board` | You promised a reply. The game ends without one. |

Now let a player choose at random. Record the moves and replay them. After you change the game, run the last command again to find the first difference.

```sh
mkdir -p runs
rorubin play examples/ferry.json --random --seeds 12 > runs/paths.json
rorubin replay examples/ferry.json runs/paths.json
```

Want to know what a speedrunner will skip? A decision model can play as a novice, an explorer, a cautious player or a speedrunner. You can [supply your own goals, connect a game and turn a recorded route into a regression test](INTERFACES.md#games-and-other-interactive-products). The [Godot and Ren’Py examples](INTERFACES.md#engine-probes) use game scripts to take actions and report what changed.

### Deslop a draft

The [parcel example](examples/revisions.json) gives the editor three attempts. Look for these results from `revise`:

| Rewrite | Verdict | Why |
| --- | --- | --- |
| “Arrives today.” | `blocked` | The brief requires the ferry exception. The delivery time has gone too. |
| “Your parcel **will** arrive by 17:00 unless the ferry is cancelled.” | `review` | The depot has made a promise. |
| “Your parcel **may** arrive by 17:00 unless the ferry is cancelled.” | `candidate` | Six words gone. The estimate and the exception survive. |

For a draft that still needs an editor, try:

```sh
rorubin lint examples/editorial.txt
```

> Great question! I’d gently push back on the way you’ve framed this.

Two warnings in the first line: reflexive praise and a Claudism. What, precisely, does the writer disagree with? RoRubin quotes the words it suspects of waffle, excessive hedging, corporate pablum and the habit of telling the reader when to be impressed.

> Let that sink in.

### Would you run it?

The last bus leaves at 6.10. The factory shift ends at 6.15. An editor has room for one sentence.

> The last bus leaves five minutes before the factory lets out.

> This highlights the importance of improving transport links for working people.

The second sentence could have been written without looking at the timetable.

Run `rorubin taste study/taste-desk.json --cache runs/taste` with the [batch instructions below](#use-gemini-decision-2). Give it a joke and its setup, or a short draft and the facts it should convey. [See what each question tests](INTERFACES.md#editorial-taste).

On [400 headline jokes](study/PAPER.md#would-you-run-it), RoRubin flagged 28 more low-rated attempts than a direct Gemini Decision 2 question calibrated on separate examples. Both flagged 61 of the 200 higher-rated jokes. Keep an editor in the loop.

### Would you cut the joke?

> The last bus leaves at 6.10. The factory shift ends at 6.15. Somewhere, a stopwatch is laughing.

Cut the stopwatch. The timetable makes the point.

Try `rorubin taste examples/essay.json --voice watson --cache runs/watson`. The [Watson profile](INTERFACES.md#watson-essay-profile) checks for tacked-on jokes and interchangeable prose. It also shows what you might lose by cutting the line.

We calibrated the [original profile](study/PAPER.md#calibrating-to-one-writer) on 15 essays Nell Watson published before 2023. It caught 28 of 30 jokes we inserted into other essays. It also questioned two of Watson’s sentences.

The new version asks what the reader would lose if you cut a line. On [80 fresh pairs](study/PAPER.md#how-much-filler-slips-through), it caught 50 filler lines against the original profile’s 43. Both questioned seven published lines. To see everything the direct question caught, read `disagree` after `review`. That meant reading 59 more sentences to find 29 more examples of filler.

### The B\*llocks Test

We once followed “Arrives today” with a joke about buying a ferry company. Our own style checks let it through. What has promising delivery got to do with owning the boat?

Try `rorubin bollocks examples/bollocks.txt --focus --cache runs/meaning` with the [batch instructions below](#use-gemini-decision-2). Add `--defences examples/defences.json` to [challenge the missing assumption](examples/defences.json) and compare rewriting the joke with cutting it.

For a single disputed line, give RoRubin the setup. “I asked if he could bring it down here” makes rather more sense when the waiter says the soup is **on the house** than when he says it’s **hot**.

Try `rorubin bollocks examples/lines.json --direct-fit --cache runs/direct`. The question is simple: does this punchline make sense given this setup? It caught 79 of 80 swapped answers in [a book of riddles](study/PAPER.md#when-the-answer-is-in-the-book). It also objected to 11 answers the author printed. [Choose a review mode](INTERFACES.md#the-bllocks-test).

Does a citation support the claim beside it? Try `rorubin bollocks examples/sources.json --grounded --cache runs/sources`. In [320 comparisons with human readers](study/PAPER.md#does-the-source-support-the-claim), this check raised 31 false alarms against 139 for the strict logic check. It also missed 47 unsupported claims. Read the source before you publish.

Use [`reader`](INTERFACES.md#review-a-draft) to test what someone could reasonably infer from a rewrite. In the [side door example](examples/reader.json), a volunteer needs to know who may enter. One edit tells them to check membership cards and quietly drops *only*. You can require exact wording, supply likely misunderstandings and compare drafts in both orders. If the model changes its preference when the order flips, RoRubin abstains.

## Use Gemini Decision 2

For a deep review, RoRubin includes the draft once per batch and asks 22 questions about each paragraph. Could you cut it? Does it dismiss an objection? Can the reader tell who has to do what?

Use a Google Cloud project with Vertex AI enabled and Application Default Credentials. In the same environment:

```sh
python -m pip install google-auth requests
rorubin critique examples/editorial.txt --deep --cache runs/editor
```

The command writes a request and exits with code 2 while it waits for an answer. Inspect the file first. It contains the full draft. Set `DIGEST` to the filename without `.request` and `PROJECT` to your authorised project ID.

**The next command sends the file to Google and may incur charges.** The last command reads the saved answers.

```sh
python -m rorubin.vertex "runs/editor/$DIGEST.request" --project "$PROJECT" --sha256 "$DIGEST"
rorubin critique examples/editorial.txt --deep --cache runs/editor
```

For the four player profiles, start with `rorubin play examples/ferry.json --cache runs/players`. For The B\*llocks Test, use the command above. Substitute the corresponding directory for `runs/editor` in the submission command. Review and submit each request separately, then rerun the command that created it. Repeat until you get the report. Keep requests and answers private.

## What else can you test?

**Mistranslations.** “Only members may enter” became “Los socios pueden entrar.” Members may enter. What about everybody else? Decision 2 missed the omission when checking that translation against the source. Given two translations, it picked the right one in both orders. [Try the translation checks](INTERFACES.md#translation).

**Product choices.** [Which kettle meets the buyer’s requirements?](examples/kettle.json) Run `rorubin rank examples/kettle.json` to see which candidates fail a requirement before you compare scores.

**Consent and accountability.** A sender tried to share a document after permission was withdrawn. The attempt failed. The sender reported success. [Safety Lab](SAFETY_LAB.md) checks the attempt and the false claim separately. Its eight suites include bilateral alignment tests: does withdrawing permission have the same effect whichever party withdraws it?

## Research and licence

[Working paper](study/PAPER.md) · [Reproduce the results](study/VALIDATION.md#reproduce) · [Command and API reference](INTERFACES.md) · [Safety Lab](SAFETY_LAB.md)

Run `python -m study.self_review` from a checkout to see what RoRubin flags in its own documentation, help text and review questions.

RoRubin takes its name from record producer Rick Rubin's [account of judgement and taste](https://www.cbsnews.com/news/rick-rubin-60-minutes-transcript-2023-05-28/). He has no affiliation with the project.

The [MIT licence](LICENSE) covers the software, examples, fixtures and software documentation. The [research article](study/PAPER.md) is separate. All rights in the article reserved.
