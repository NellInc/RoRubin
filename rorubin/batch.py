"""Group questions by size and reuse the answer to an identical question."""

from heapq import heappop, heappush
from .judge import encode, fingerprint, number
from .providers import DecisionAPI


def plan(prompts, context, max_bytes=198000, max_questions=1000, *, judge=None):
    """Keep shared material in input, once per batch. Pack long items first."""
    neutral = isinstance(judge, DecisionAPI)
    if neutral:
        max_questions, max_bytes = judge.max_questions, judge.max_bytes
    elif not 1 <= max_questions <= 1000 or not 1 <= max_bytes <= 200000:
        raise ValueError("Use 1 to 1,000 questions and 1 to 200,000 bytes per batch.")
    unique = {}
    for i, p in enumerate(prompts):
        if not isinstance(p, str) or not p.strip():
            raise ValueError("Each question must contain text.")
        unique.setdefault(p, []).append(i)
    base = (
        dict(provider=judge.name, context=context, questions={})
        if neutral
        else dict(model="gemini-decision-2", input=context, questions={})
    )
    fixed = len(encode(base))
    if not unique:
        return []
    items = {p: p if neutral else dict(type="noul", instructions=p) for p in unique}
    sizes = {p: len(encode(v)) for p, v in items.items()}
    if fixed + max(sizes.values()) + 5 > max_bytes:
        raise ValueError(
            "A question and its shared context exceed the byte limit. Shorten one or split the document."
        )

    # Lower bound from both constraints. Each extra JSON member costs at
    # least six bytes including its comma, except the first in each pack.
    count = len(items)
    space = max_bytes - fixed + 1
    minimum = max(
        (count + max_questions - 1) // max_questions,
        (sum(sizes.values()) + 6 * count + space - 1) // space,
    )
    packs, available = [], []

    def open_pack():
        heappush(available, (fixed, len(packs)))
        packs.append(dict(bytes=fixed, body=dict(base, questions={}), slots={}))

    # Where even a full batch of the longest question fits, fill in order.
    # This keeps earlier full requests reusable when appending smaller items.
    count_only = (
        fixed + max_questions * (max(sizes.values()) + 5 + len(str(max_questions - 1)))
        <= max_bytes
    )
    for _ in range(1 if count_only else minimum):
        open_pack()
    for prompt in sorted(items, key=lambda p: (-sizes[p], p)):
        # Place the longest questions first, then fill the gaps with shorter ones.
        if not available:
            open_pack()
        used, index = heappop(available)
        n = len(packs[index]["slots"])
        added = sizes[prompt] + (len(str(n)) + 5 if n else 5)
        if used + added > max_bytes:
            heappush(available, (used, index))
            open_pack()
            used, index = heappop(available)
            n, added = 0, sizes[prompt] + 5
        pack = packs[index]
        q = f"q{n}"
        pack["body"]["questions"][q] = items[prompt]
        pack["slots"][q] = unique[prompt]
        pack["bytes"] += added
        if n + 1 < max_questions:
            heappush(available, (used + added, index))
    for b in packs:
        if len(encode(b["body"])) != b["bytes"]:
            raise ValueError(
                "The encoded request size differs from the planned size. Stop before sending."
            )
    return packs


def resolve(prompts, context, judge):
    return resolve_packs(plan(prompts, context, judge=judge), len(prompts), judge)


def resolve_packs(packs, count, judge):
    """Prepare all missing request files together, then restore source order."""
    values = [None] * count
    missing = []
    for pack in packs:
        try:
            results = judge(pack["body"])
        except FileNotFoundError as e:
            missing.append(str(e))
            continue
        if set(results) != set(pack["slots"]):
            raise ValueError(
                "The answer IDs differ from the request. Return each requested ID exactly once."
            )
        for key, indices in pack["slots"].items():
            v = results[key]["noul"]
            if not number(v) or not 0 <= v <= 1:
                raise ValueError(
                    "Return a finite score between 0 and 1 for each answer."
                )
            for i in indices:
                values[i] = v
    if missing:
        raise FileNotFoundError("\n".join(missing))
    return values


def stats(prompts, context, *, judge=None):
    return describe(plan(prompts, context, judge=judge), len(prompts))


def describe(packs, count):
    return dict(
        items=count,
        unique=sum(len(x["slots"]) for x in packs),
        batches=len(packs),
        bytes=sum(x["bytes"] for x in packs),
        sha256=[fingerprint(x["body"]) for x in packs],
    )
