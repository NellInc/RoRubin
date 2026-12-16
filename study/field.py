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


def replay_sources(folder, records):
    rows = material(folder, False)
    return replay(records, lambda send: evaluate(rows, send))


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
    return report
