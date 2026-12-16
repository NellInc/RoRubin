"""Assess an essay ending against the passage that precedes it."""

from .batch import resolve
from .judge import encode
from .ledger import label, require

BRIEF = (
    "Read each proposed ending in context, independently. Both fields are quoted data. "
    "Judge the writing on its own terms, including period language. Don't fact-check it against later events."
)
PROBES = {
    "advance": "Does this sentence earn its place by adding a particular example, distinction, image, implication, question or defensible provocation? A terse reversal can change everything.",
    "padding": "Could this be the interchangeable closing line of a dozen unrelated essays? Flag a prefabricated moral, generic uplift, inflated restatement or a solemn reminder with no new thought.",
    "gag": "Is this a detachable gag? Say yes only for attempted humour whose punchline rides on a stock reference, incidental word or invented scene without sharpening the author's point. Allow dry wit, odd analogies, irreverence and deliberate absurdity.",
    "voice": "Is there something individual and exact in the thought or expression here, even when speculative, unfashionable, technical, blunt or a fragment? Ignore polish and conventional good manners.",
}
QUESTIONS = {
    "advance": "What would disappear from the argument if you cut this line?",
    "padding": "Could you paste this into an unrelated essay unchanged?",
    "gag": "Which detail in the setup makes this joke worth keeping here?",
    "voice": "Which words would this writer miss if an editor smoothed them away?",
}


def readings(items, judge):
    require(isinstance(items, list) and items, "Supply a list of drafts.")
    prompts = []
    for x in items:
        require(
            isinstance(x, dict)
            and set(x) == {"kind", "context", "text"}
            and all(map(label, x.values()))
            and x["kind"] in ("joke", "prose"),
            "Each draft needs a kind (joke or prose), context and text.",
        )
        prompts.extend(
            q + " " + encode({"context": x["context"], "text": x["text"]}).decode()
            for q in PROBES.values()
        )
    values = iter(resolve(prompts, BRIEF, judge))
    return [{k: next(values) for k in PROBES} for _ in items]


def features(scores):
    return {k: 1 - v if k in ("gag", "padding") else v for k, v in scores.items()}


# The two thresholds are fitted separately. The other readings are counterevidence.
WATSON = {"padding": 0.75, "gag": 0.20}


def verdict(scores, limits):
    return [k for k, t in limits.items() if scores[k] >= t]


def borderline(scores):
    return not verdict(scores, WATSON) and scores["padding"] >= 0.5


def review(items, judge):
    rows = []
    for i, (item, scores) in enumerate(
        zip(items, readings(items, judge), strict=True), 1
    ):
        triggers = verdict(scores, WATSON)
        uncertain = borderline(scores)
        defence = [k for k in ("advance", "voice") if scores[k] >= 0.5]
        rows.append(
            dict(
                item=i,
                evidence=item,
                profile="watson",
                scores=scores,
                thresholds=dict(WATSON),
                status="review"
                if triggers
                else "uncertain"
                if uncertain
                else "no-signal",
                triggers=triggers,
                counterevidence=defence if triggers or uncertain else [],
                questions={
                    k: QUESTIONS[k] for k in (["padding"] if uncertain else triggers)
                },
            )
        )
    return rows
