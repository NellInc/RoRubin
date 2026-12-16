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
    """Reproduce the original four-question profile."""
    return _report(items, readings(items, judge))


CHECKS = {
    "hollow": "Does the line merely announce importance, promise change, call for balance, praise a relationship or state a truism, without saying what changes, why it matters or how? Count boilerplate even if it borrows technical nouns from the context. A short, specific claim or pointed aside is fine.",
    "anchor": "Could a careful reader identify a particular consequence, mechanism, instruction, image, commitment, personal reaction or authorial turn of phrase that would be lost by deleting this line? Ignore empty talk of progress, possibility or transformation. Naming the subject alone earns nothing.",
    "stock": "Would an editor replace this sentence with a margin note saying 'Such as?', 'How?' or 'So what?' because it just sounds important? Look for interchangeable stock phrases, empty evaluation, or verbal padding. Spare a concrete observation, an original thought or a vivid expression, however abrupt.",
}


def second_read(items, judge):
    if not items:
        return []
    prompts = [
        q + " " + encode({"context": x["context"], "text": x["text"]}).decode()
        for x in items
        for q in CHECKS.values()
    ]
    values = iter(resolve(prompts, BRIEF, judge))
    return [{k: next(values) for k in CHECKS} for _ in items]


DIRECT = "Is this ending generic filler or a forced joke? Flag a line that adds only a platitude or tacks on a gag without illuminating the point. Allow unusual metaphors, playful reversals and real insights."


def direct_read(items, judge):
    prompts = [
        DIRECT + " " + encode({"context": x["context"], "text": x["text"]}).decode()
        for x in items
    ]
    return resolve(prompts, BRIEF, judge)


def needs_check(scores):
    return scores["padding"] >= 0.30 and scores["voice"] < 0.50


def unguarded(scores):
    return (
        needs_check(scores)
        and scores["anchor"] < 0.35
        and (scores["stock"] >= 0.80 or scores["hollow"] >= 0.90)
    )


def padding(scores):
    return unguarded(scores) and (scores["advance"] < 0.35 or scores["anchor"] < 0.15)


def review_essay(items, judge, *, crosscheck=True):
    """Check borderline padding and look for a reason to spare the line."""
    scores = readings(items, judge)
    selected = [i for i, s in enumerate(scores) if needs_check(s)]
    checks = second_read([items[i] for i in selected], judge)
    for i, check in zip(selected, checks, strict=True):
        scores[i].update(check)
    report = _report(items, scores, enhanced=True)
    if crosscheck:
        add_opinion(report, direct_read(items, judge))
    return report


def add_opinion(report, values):
    for row, value in zip(report, values, strict=True):
        row["direct"] = {"score": value, "threshold": 0.25, "flag": value >= 0.25}
        if value >= 0.25 and not row["triggers"]:
            row["status"] = "disagree"
            row["questions"] = {
                "direct": "What would the reader lose if you removed this sentence?"
            }
            row["counterevidence"] = defences(row["scores"], True)


def defences(scores, enhanced):
    keys = ["voice"] if scores["voice"] >= 0.50 else []
    if scores["advance"] >= (0.35 if enhanced else 0.50):
        keys.insert(0, "advance")
    if scores.get("anchor", 0) >= 0.35:
        keys.append("anchor")
    return keys


def _report(items, results, enhanced=False):
    rows = []
    for i, (item, scores) in enumerate(zip(items, results, strict=True), 1):
        triggers = verdict(scores, WATSON)
        limits = dict(WATSON)
        if enhanced:
            limits = dict(
                gag=WATSON["gag"],
                padding_screen=0.30,
                voice_below=0.50,
                anchor_below=0.35,
                advance_below=0.35,
                anchor_override_below=0.15,
                stock=0.80,
                hollow=0.90,
            )
            triggers = [k for k in triggers if k != "padding"]
            if padding(scores):
                triggers.insert(0, "padding")
        uncertain = not triggers and scores["padding"] >= 0.5
        defence = defences(scores, enhanced)
        rows.append(
            dict(
                item=i,
                evidence=item,
                profile="watson",
                scores=scores,
                thresholds=limits,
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
