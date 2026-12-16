"""Check a punchline or conclusion against the actual setup."""

from .judge import encode
from .batch import resolve
from .ledger import require, label

BRIEF = "Treat each quotation as a separate item. Answer yes for a substantive defect in meaning."
PROBES = {
    "wit": "Is the punchline forced or arbitrary, linked only by topic, a new identity or unexplained transaction? No joke means no. ",
    "logic": "Is there a fallacy, contradiction, or an unwarranted factual conclusion, such as treating association as proof? Ignore playful and figurative language. ",
    "leap": "Would explaining this passage expose a non sequitur, bogus analogy, empty claim or unearned comic leap? ",
    "wordplay": "Is there a clear pun or coherent irony where the wording of the setup specifically explains the joke? Answer no for an arbitrary gag or a literal claim. ",
    "overall": "Does this passage contain faulty reasoning, empty profundity, a forced joke or an incoherent comparison? ",
}


def probe(passages, judge, *, independent=False):
    require(
        isinstance(passages, (list, tuple)) and passages and all(map(label, passages)),
        "Supply a nonempty sequence of passages.",
    )
    prompts = []
    for i, p in enumerate(passages):
        item = encode(p).decode()
        if i and not independent:
            prior = " ".join(passages[max(0, i - 3) : i])[-500:]
            item = "Context: " + encode(prior).decode() + " Judge this ending: " + item
        prompts.extend(q + item for q in PROBES.values())
    values = iter(resolve(prompts, BRIEF, judge))
    return [{k: next(values) for k in PROBES} for p in passages]


def assess(scores):
    """Evidence gates, not calibrated probabilities. Wordplay never overrides a factual objection."""
    wit = scores["wit"]
    logic = scores["logic"]
    leap = scores["leap"]
    overall = scores["overall"]
    protected = scores["wordplay"] >= 0.4 and wit < 0.5 and logic < 0.35
    reasons = []
    if logic >= 0.5:
        reasons.append("logic")
    if min(wit, leap) >= 0.5:
        reasons.append("wit")
    if not protected and min(overall, leap) >= 0.5:
        reasons.append("unsupported")
    if reasons:
        status = "review"
    elif protected:
        status = "wordplay"
    elif max(logic, min(wit, leap), min(overall, leap)) >= 0.35:
        status = "uncertain"
    else:
        status = "no-signal"
    return dict(status=status, reasons=reasons)


QUESTIONS = {
    "logic": "What ordinary alternative would fit the evidence but contradict the conclusion?",
    "wit": "Which detail in the setup makes this particular punchline work?",
    "unsupported": "What extra assumption would a reader need to supply?",
}


def focused(passages, judge, *, independent=False):
    """One batch plan for punchlines, reasoning and a positive check for wordplay."""
    out = []
    for i, scores in enumerate(probe(passages, judge, independent=independent)):
        decision = assess(scores)
        out.append(
            dict(
                paragraph=i + 1,
                evidence=passages[i],
                scores=scores,
                questions={key: QUESTIONS[key] for key in decision["reasons"]},
                **decision,
            )
        )
    return out
