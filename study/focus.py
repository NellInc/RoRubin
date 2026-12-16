"""Blind, matched comparison of the focused check, raw Decision 2 and the old screen."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from rorubin.bollocks import direct, screen
from rorubin.focus import focused
from rorubin.judge import fingerprint, number
from rorubin.ledger import require
from .meaning import interval

ROOT = Path(__file__).parent
PANEL = ROOT / "focus-pairs.json"
RECORDS = ROOT / "focus-observations.jsonl"
SUMMARY = ROOT / "focus-results.json"
ARMS = ("direct", "eight", "focused")
STRATA = ("joke-ending", "joke-setup", "reason-ending", "reason-setup")


def groups():
    require(
        sha256(PANEL.read_bytes()).hexdigest()
        == "95dfd7fe41d397808dc94f256f844d88a8870b08aa0b0e25f871d958108c2dc7",
        "Panel digest changed",
    )
    data = json.loads(PANEL.read_text(encoding="utf8"))
    require(
        set(data) == set(STRATA) and all(len(rows) == 30 for rows in data.values()),
        "Panel size changed",
    )
    batches = [[] for _ in range(10)]
    for family in STRATA:
        for i, triple in enumerate(data[family]):
            fixed = triple[0] if family.endswith("ending") else triple[2]
            parity = int(fingerprint(fixed)[0], 16) % 2
            for side in (0, 1):
                text = " ".join(
                    (fixed, triple[side + 1])
                    if family.endswith("ending")
                    else (triple[side], fixed)
                )
                batches[i % 5 + 5 * (parity ^ side)].append(
                    dict(
                        pair=f"{family}:{i + 1}",
                        family=family,
                        expected=not side,
                        text=text,
                    )
                )
    require(len({r["text"] for b in batches for r in b}) == 240, "Duplicate passage")
    return [sorted(b, key=lambda r: fingerprint(r["text"])) for b in batches]


def evaluate(send):
    rows = []
    for n, batch in enumerate(groups()):
        texts = [r["text"] for r in batch]
        for arm in ARMS[n % 3 :] + ARMS[: n % 3]:

            def judge(body):
                return send(arm, body)

            if arm == "direct":
                for r, v in zip(batch, direct(texts, judge), strict=True):
                    r["direct"] = v >= 0.5
            elif arm == "eight":
                for r, item in zip(
                    batch, screen(texts, judge, independent=True), strict=True
                ):
                    r["eight"] = item["status"] == "review"
            else:
                for r, item in zip(
                    batch, focused(texts, judge, independent=True), strict=True
                ):
                    r["focused"] = item["status"] == "review"
                    r["status"] = item["status"]
                    r["reasons"] = item["reasons"]
                    r["embedded"] = item["scores"]["overall"] >= 0.5
        for r in batch:
            r["both"] = r["direct"] and r["eight"]
            r["either"] = r["direct"] or r["eight"]
        rows.extend(batch)
    return rows


def replay(records, experiment=evaluate):
    stream = iter(records)

    def score(arm, body):
        r = next(stream, None)
        require(r and r["sha256"] == fingerprint(body), "Missing or mismatched request")
        require(
            len(r["values"]) == len(body["questions"])
            and all(number(v) and 0 <= v <= 1 for v in r["values"]),
            "Invalid answers",
        )
        require(
            type(r["tokens"]) is int
            and r["tokens"] > 0
            and number(r["seconds"])
            and r["seconds"] > 0,
            "Invalid meter",
        )
        r["_arm"] = arm
        return {f"q{i}": {"noul": v} for i, v in enumerate(r["values"])}

    rows = experiment(score)
    require(next(stream, None) is None, "Extra answers")
    return rows


def counts(rows, arm):
    tally = Counter()
    pairs = Counter()
    for r in rows:
        tally[
            "tp"
            if r["expected"] and r[arm]
            else "fn"
            if r["expected"]
            else "fp"
            if r[arm]
            else "tn"
        ] += 1
        pairs[r["pair"]] += int(r[arm] == r["expected"])
    return dict(
        tp=tally["tp"],
        fp=tally["fp"],
        fn=tally["fn"],
        tn=tally["tn"],
        correct=tally["tp"] + tally["tn"],
        pairs=sum(v == 2 for v in pairs.values()),
    )


def summary(records):
    records = [dict(r) for r in records]
    rows = replay(records)
    output = {}
    for name in ("all", "joke", "reason", *STRATA):
        sub = [r for r in rows if name == "all" or r["family"].startswith(name)]
        output[name] = {
            arm: counts(sub, arm) for arm in (*ARMS, "both", "either", "embedded")
        }

    def as_scores(arm):
        return [dict(r, scores={"flag": int(r[arm])}) for r in rows]

    output["differences_pp"] = {
        arm: interval(as_scores("focused"), as_scores(arm))
        for arm in ("direct", "eight")
    }
    output["statuses"] = dict(Counter(r["status"] for r in rows))
    output["wordplay_faults"] = sum(
        r["status"] == "wordplay" and r["expected"] for r in rows
    )
    output["uncertain_faults"] = sum(
        r["status"] == "uncertain" and r["expected"] for r in rows
    )
    output["batch_flips"] = sum(r["direct"] != r["embedded"] for r in rows)
    output["cost"] = {}
    for arm in ARMS:
        calls = [r for r in records if r["_arm"] == arm]
        output["cost"][arm] = dict(
            requests=len(calls),
            questions=sum(len(r["values"]) for r in calls),
            tokens=sum(r["tokens"] for r in calls),
            seconds=round(sum(r["seconds"] for r in calls), 4),
        )
    return output


if __name__ == "__main__":
    require(
        sha256(RECORDS.read_bytes()).hexdigest()
        == "db4ded8f4879c0d28a16f0018523def8008c125f19b3c7ccf83483bef5729acc",
        "Recorded answers changed",
    )
    data = [json.loads(line) for line in RECORDS.read_text().splitlines()]
    result = summary(data)
    if sys.argv[1:] == ["--check"]:
        require(result == json.loads(SUMMARY.read_text()), "Summary changed")
        print("Verified requests, score mapping, paired results and meters.")
    else:
        print(json.dumps(result, indent=2))
