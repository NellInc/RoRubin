"""English editing diagnostics. Offsets index the original text."""

import re
from collections import Counter

RULES = {
    "throat-clearing": (
        r"\b(?:it(?: is|'s) (?:important|worth|essential) to (?:note|remember|mention|recognize)(?: that)?|as (?:we|you) (?:delve|navigate)|in (?:today['’]s|an?) (?:ever[- ](?:changing|evolving)|fast[- ]paced|rapidly evolving|increasingly complex|digital) (?:world|landscape|era|age)|let['’]s dive (?:right )?in)\b",
        "Try starting with the next claim. Does the reader lose anything?",
    ),
    "padding": (
        r"\b(?:in order to|due to the fact that|at this point in time|in the event that|for the purpose of|has the ability to|a wide (?:range|variety) of|in terms of|when all is said and done|in the process of|each and every|needless to say)\b",
        "Try a direct verb or a shorter connective.",
    ),
    "hype": (
        r"\b(?:revolutionary|game[- ]changing|groundbreaking|cutting[- ]edge|world[- ]class|best[- ]in[- ]class|unparalleled|next[- ]generation|transformative|seamlessly|unprecedented|state[- ]of[- ]the[- ]art|unleash(?:es)?|unlock(?:ing)? the (?:full )?potential)\b",
        "Which observable change earns this description?",
    ),
    "absolute": (
        r"\b(?:guaranteed|guarantees|zero risk|100% (?:safe|accurate|reliable)|never fails?|completely eliminates?|without exception)\b",
        "Specify the population, failure boundary and supporting test.",
    ),
    "empty-transition": (
        r"(?m)^[ \t]*(?:in conclusion|to sum (?:it all )?up|in summary|all things considered|furthermore|moreover|last but not least),",
        "Check whether the transition adds structure or only another lead-in.",
    ),
    "stock-contrast": (
        r"\bnot (?:just|only|merely) [^.!?\n]{1,80}(?:but (?:also )?|[,;:]\s*it['’]s )",
        "Name the distinction directly unless the rhythm matters.",
    ),
}
WORD = re.compile(r"\b[\w’'-]+\b")


def mask(text, protected=()):
    """Protected ranges are half-open. Skip fenced code, inline code and quoted blocks."""
    ranges = list(protected)
    for a, b in ranges:
        if not 0 <= a <= b <= len(text):
            raise ValueError("invalid protected span")
    ranges += [
        m.span()
        for m in re.finditer(
            r"(?ms)^\x60{3}.*?(?:^\x60{3}[^\n]*|\Z)|^>.*?$|\x60[^\x60\n]+\x60|https?://\S+",
            text,
        )
    ]
    masked = list(text)
    for a, b in ranges:
        masked[a:b] = ["\n" if c == "\n" else " " for c in text[a:b]]
    return "".join(masked), ranges


def sentences(clean):
    """Matching numbers across table rows are data, not repeated sentences."""

    def table_row(match):
        cells = match[0].split("|")[1:-1]
        if sum(bool(re.fullmatch(r"\s*[\d,]+(?:\.\d+)?%?\s*", c)) for c in cells) >= 2:
            return " " * len(match[0])
        return match[0]

    prose = re.sub(r"(?m)^[ \t]*\|[^\n]*\|[ \t]*$", table_row, clean)
    return re.finditer(r"[^.!?\n]+[.!?]*", prose)


def review(text, protected=()):
    clean, ranges = mask(text, protected)
    hits = []

    def flag(rule, a, b, why, **extra):
        if any(a < y and b > x for x, y in ranges):
            return
        hits.append(
            dict(
                rule=rule,
                start=a,
                end=b,
                line=text.count("\n", 0, a) + 1,
                evidence=text[a:b],
                question=why,
                **extra,
            )
        )

    for rule, (pattern, why) in RULES.items():
        for m in re.finditer(pattern, clean, re.I):
            flag(rule, *m.span(), why)
    previous = []
    for m in sentences(clean):
        sentence = m[0].strip()
        a = m.start() + len(m[0]) - len(m[0].lstrip())
        words = WORD.findall(sentence.lower())
        if len(words) < 4:
            continue
        if len(words) > 40:
            flag(
                "sentence-load",
                a,
                a + len(sentence),
                "Can the reader find the action on first reading?",
                words=len(words),
            )
        tokens = set(words)
        for past, start, old in reversed(previous[-12:]):
            if len(words) < 7:
                break
            if re.findall(r"\d+", sentence) != re.findall(r"\d+", old):
                continue
            neg = {
                "not",
                "never",
                "without",
                "no",
                "except",
                "unless",
                "before",
                "after",
            }
            if tokens & neg != past & neg:
                continue
            sim = len(tokens & past) / len(tokens | past)
            if sim >= 0.78:
                flag(
                    "echo",
                    a,
                    a + len(sentence),
                    "What changes since the earlier sentence? Keep deliberate refrains.",
                    earlier=start,
                    overlap=round(sim, 3),
                )
                break
        previous.append((tokens, a, sentence))
    hits.sort(key=lambda h: h["start"])
    words = len(WORD.findall(clean))
    return dict(
        words=words,
        counts=dict(Counter(h["rule"] for h in hits)),
        findings=hits,
        signals_per_100_words=round(100 * len(hits) / max(1, words), 2),
    )
