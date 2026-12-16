"""Compare raw Decision 2 and RoRubin; publish scores without republishing passages."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from rorubin.batch import resolve
from rorubin.connection import BRIEF, LIMITS, audit_lines
from rorubin.judge import encode, fingerprint, number
from rorubin.ledger import require
from .connection import RAW
from .focus import ROOT, replay
from .meaning import interval
from .field_sources import material

ARMS = ("raw", "positive", "lines", "grounded")
POSITIVE = {
    "argument": "Does this evidence support this claim?",
    "joke": "Does this punchline make sense given this setup?",
}


def batches(rows):
    count = len(rows) // (28 if len(rows) == 112 else 30)
    groups = [[] for _ in range(count)]
    for i, r in enumerate(rows):
        if r["item"]["purpose"] == "argument":
            index = i % count
        else:
            slot = (i // 4) % count
            index = (slot + (i % 4) * (count // 4)) % count
        groups[index].append(r)
    for group in groups:
        require(len({r["pair"] for r in group}) == len(group), "Group overlap")
        yield sorted(group, key=lambda r: fingerprint(r["item"]))


def evaluate(rows, send):
    out = []
    for n, batch in enumerate(batches(rows)):
        items = [r["item"] for r in batch]
        results = [
            dict(
                key=r["key"],
                pair=r["pair"],
                tag=r["tag"],
                sha256=fingerprint(r["item"]),
            )
            for r in batch
        ]
        for arm in ARMS[n % 4 :] + ARMS[: n % 4]:

            def judge(body):
                return send(arm, body)

            if arm in ("raw", "positive"):
                qs = RAW if arm == "raw" else POSITIVE
                values = resolve(
                    [qs[x["purpose"]] + " " + encode(x).decode() for x in items],
                    BRIEF,
                    judge,
                )
            else:
                answers = audit_lines(items, judge, grounded=arm == "grounded")
                values = [
                    r["fit" if arm == "grounded" else "strength"] for r in answers
                ]
            for r, v in zip(results, values, strict=True):
                r[arm] = v
        out.extend(results)
    return out


def decision(row, arm):
    kind = "joke" if row["pair"].startswith("j") else "argument"
    if arm == "grounded":
        return row[arm] < LIMITS[kind]
    if arm == "matched":
        return row["positive"] < (0.2 if kind == "argument" else 0.6)
    if arm == "positive":
        return row[arm] < 0.5
    return row[arm] >= 0.5


def stats(rows):
    report = {}
    for name, prefix in (("claims", "c"), ("riddles", "j")):
        sub = [r for r in rows if r["pair"].startswith(prefix)]
        correct = {}
        table = report[name] = {}
        for arm in (*ARMS, "matched"):
            flagged = Counter()
            panel = []
            for r in sub:
                if arm != "matched":
                    require(number(r[arm]) and 0 <= r[arm] <= 1, "Invalid score")
                flag = decision(r, arm)
                flagged[r["tag"]] += int(flag)
                panel.append(
                    dict(
                        pair=r["pair"],
                        expected=r["tag"] not in ("print", "SUPPORTS"),
                        scores={"flag": int(flag)},
                    )
                )
            correct[arm] = panel
            table[arm] = dict(
                flagged=dict(flagged),
                correct=sum(bool(p["scores"]["flag"]) == p["expected"] for p in panel),
            )
        table["grounded_minus_pp"] = {
            k: interval(correct["grounded"], correct[k])
            for k in (*ARMS[:-1], "matched")
        }
    return report


def selection(rows):
    """Take disagreements first, one per block, then pad with agreements."""
    eligible = [r for r in rows if r["pair"].startswith("j")]

    def priority(r):
        return (
            decision(r, "grounded") == decision(r, "positive"),
            fingerprint(r["key"]),
        )

    by_group = {}
    for r in sorted(eligible, key=priority):
        by_group.setdefault(r["pair"], r)
    return sorted(
        list(by_group.values())[:8], key=lambda r: fingerprint(["blind", r["key"]])
    )


def load(name):
    return [
        json.loads(s) for s in (ROOT / name).read_text(encoding="utf8").splitlines()
    ]


def metrics(rows, records):
    require(
        len(rows) == 480 and len({r["sha256"] for r in rows}) == 480, "Wrong sample"
    )
    require(
        Counter(r["tag"] for r in rows)
        == Counter(SUPPORTS=160, REFUTES=80, NOT_ENOUGH_INFO=80, print=80, swap=80),
        "Changed balance",
    )
    require(len(records) == 64, "Wrong batch count")
    report = stats(rows)
    report["usage"] = {}
    for arm in ARMS:
        group = [r for i, r in enumerate(records) if ARMS[(i // 4 + i % 4) % 4] == arm]
        report["usage"][arm] = dict(
            tokens=sum(r["tokens"] for r in group),
            seconds=round(sum(r["seconds"] for r in group), 5),
            questions=sum(len(r["values"]) for r in group),
        )
    report["uncertain"] = dict(
        Counter(
            r["tag"]
            for r in rows
            if r["pair"].startswith("c") and 0.2 <= r["grounded"] < 0.5
        )
    )
    report["ballot"] = [r["key"] for r in selection(rows)]
    ratings = "NNNNNNNY"
    report["reader"] = dict(ratings=ratings, agreements=agreement(rows, ratings))
    return report


PINS = {
    "field-development.jsonl": "267224b3417604715ab2d54e73c19011f6747efc632963f30b54e0b620fff819",
    "field-observations.jsonl": "5f48aa746e195352750fa852e36c32440f5c33cdf8d851ddbb23bc7f2679fdc4",
    "field-scores.jsonl": "3aac43dff88f29b9bc4397b360473eb91aa43ed5d8ee8500553cb43a2d7787b2",
}


def verify_sources(folder, records, scores):
    requests = []

    def run(send):
        def checked(arm, body):
            requests.append((arm, body))
            return send(arm, body)

        return evaluate(material(folder, False), checked)

    require(replay(records, run) == scores, "Responses do not match source texts")

    def direct(send):
        statuses = []
        for group in batches(material(folder, False)):
            results = audit_lines(
                [r["item"] for r in group],
                lambda b: send("positive", b),
                direct_fit=True,
            )
            statuses.extend(r["status"] == "review" for r in results)
        return statuses

    require(
        replay([r for r in records if r["_arm"] == "positive"], direct)
        == [decision(r, "positive") for r in scores],
        "Direct mode differs from raw requests or decisions",
    )
    require(
        fingerprint(requests)
        == "d19f82f5e657fcdb4529e7c2e473c73dd1a8f0d9ccadda7f61a6cd909b361577",
        "Frozen requests changed",
    )
    original = material(folder, True)
    require(
        {fingerprint(r["item"]) for r in original}
        == {r["sha256"] for r in load("field-development.jsonl")},
        "Changed development inputs",
    )

    def sentences(rows):
        return {r["item"][k] for r in rows for k in ("setup", "line")}

    require(
        sentences(original).isdisjoint(sentences(material(folder, False))),
        "Shared input",
    )


def ballot(folder, scores):
    texts = {fingerprint(r["item"]): r["item"] for r in material(folder, False)}
    sheet = [
        "# Does the answer fit?",
        "For each riddle, can you see a specific connection that makes the answer work? Allow old idioms, wordplay and groaners. You needn’t find it funny.",
        "**Y** = I see it. **N** = I see no connection. **U** = unclear.",
    ]
    for letter, r in zip("ABCDEFGH", selection(scores), strict=True):
        x = texts[r["sha256"]]
        sheet.extend([f"**{letter}. {x['setup']}**", x["line"]])
    return "\n\n".join(sheet)


def agreement(scores, ratings):
    require(
        len(ratings) == 8 and set(ratings) <= set("YNU"), "Use eight Y/N/U ratings."
    )
    pairs = [
        (r, c == "N")
        for r, c in zip(selection(scores), ratings, strict=True)
        if c != "U"
    ]
    return dict(
        definite=len(pairs),
        unclear=ratings.count("U"),
        book=sum((r["tag"] == "swap") == fault for r, fault in pairs),
        **{
            arm: sum(decision(r, arm) == fault for r, fault in pairs)
            for arm in (*ARMS, "matched")
        },
    )


def main():
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--sources",
        type=Path,
        help="Directory with the two pinned files; needs DuckDB.",
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument(
        "--ballot",
        action="store_true",
        help="Print the blind reading sheet. Requires --sources.",
    )
    mode.add_argument(
        "--ratings", help="Count agreements with eight Y/N/U judgements, A through H."
    )
    args = p.parse_args()
    for name, pin in PINS.items():
        require(
            sha256((ROOT / name).read_bytes()).hexdigest() == pin,
            "Changed data: " + name,
        )
    scores = load("field-scores.jsonl")
    records = load("field-observations.jsonl")
    if args.sources:
        verify_sources(args.sources, records, scores)
        print(
            "Verified original inputs, split, batch digests and response mapping.",
            file=sys.stderr,
        )
    if args.ballot:
        if not args.sources:
            p.error("--ballot needs --sources")
        print(ballot(args.sources, scores))
        return
    if args.ratings is not None:
        print(json.dumps(agreement(scores, args.ratings.strip().upper()), indent=2))
        return
    report = metrics(scores, records)
    if args.check:
        require(
            report == json.loads((ROOT / "field-results.json").read_text()),
            "Field results changed",
        )
        print("Verified published field scores, selection, intervals and usage.")
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
