"""Second frozen trial: hold the line fixed and tell both readers what it is meant to do."""

from hashlib import sha256
import json
import sys
from .focus import ROOT, counts, replay
from .meaning import interval
from rorubin.batch import resolve
from rorubin.ledger import require
from rorubin.judge import fingerprint, encode
from rorubin.connection import audit_lines, BRIEF
from rorubin.focus import focused

PANEL = ROOT / "connection-pairs.json"
RECORDS = ROOT / "connection-observations.jsonl"
SUMMARY = ROOT / "connection-results.json"
ARMS = ("raw", "lines", "focused")
RAW = {
    "joke": "Does this punchline fail as a joke given this particular setup?",
    "argument": "Does this conclusion go beyond what the stated premises justify?",
}


def groups():
    require(
        sha256(PANEL.read_bytes()).hexdigest()
        == "771b3e8eba5685f2ee1bda60e1d479e83919b9f94666ca2fda4fbb784b49124c",
        "Panel changed",
    )
    cases = json.loads(PANEL.read_text(encoding="utf8"))
    batches = [[] for _ in range(8)]
    for kind, examples in cases.items():
        for n, (bad, good, line) in enumerate(examples):
            parity = int(fingerprint(line)[0], 16) % 2
            for i, setup in enumerate((bad, good)):
                item = dict(purpose=kind, setup=setup, line=line)
                batches[n % 4 + 4 * (i ^ parity)].append(
                    dict(pair=f"{kind}:{n + 1}", expected=i == 0, item=item)
                )
    return [sorted(b, key=lambda r: fingerprint(r["item"])) for b in batches]


def evaluate(send):
    rows = []
    for n, batch in enumerate(groups()):
        items = [r["item"] for r in batch]
        for arm in ARMS[n % 3 :] + ARMS[: n % 3]:

            def judge(body):
                return send(arm, body)

            if arm == "raw":
                scores = resolve(
                    [
                        RAW[item["purpose"]] + " " + encode(item).decode()
                        for item in items
                    ],
                    BRIEF,
                    judge,
                )
                flags = [s >= 0.5 for s in scores]
            elif arm == "lines":
                responses = audit_lines(items, judge)
                flags = [r["status"] == "review" for r in responses]
                for r, item in zip(batch, responses, strict=True):
                    r["uncertain"] = item["status"] == "uncertain"
                    r["split"] = item["split"]
            else:
                texts = [item["setup"] + " " + item["line"] for item in items]
                flags = [
                    r["status"] == "review"
                    for r in focused(texts, judge, independent=True)
                ]
            for row, v in zip(batch, flags, strict=True):
                row[arm] = v
        rows.extend(batch)
    return rows


def summary(records):
    records = [dict(r) for r in records]
    rows = replay(records, evaluate)
    d = {}
    for kind in ("all", "joke", "argument"):
        sub = [r for r in rows if kind == "all" or r["item"]["purpose"] == kind]
        d[kind] = {arm: counts(sub, arm) for arm in ARMS}

    def panel(arm):
        return [dict(row, scores={"flag": int(row[arm])}) for row in rows]

    d["lines_minus_raw_pp"] = interval(panel("lines"), panel("raw"))
    d["uncertain"] = sum(r["uncertain"] for r in rows)
    d["uncertain_faults"] = sum(r["uncertain"] and r["expected"] for r in rows)
    d["exploratory_review_split"] = {
        k: dict(
            flagged=len(subset), false_alarms=sum(not r["expected"] for r in subset)
        )
        for k, subset in (
            ("split", [r for r in rows if r["lines"] and r["split"]]),
            ("unanimous", [r for r in rows if r["lines"] and not r["split"]]),
        )
    }
    d["cost"] = {}
    for arm in ARMS:
        calls = [r for r in records if r["_arm"] == arm]
        d["cost"][arm] = dict(
            requests=len(calls),
            questions=sum(len(r["values"]) for r in calls),
            tokens=sum(r["tokens"] for r in calls),
            seconds=round(sum(r["seconds"] for r in calls), 4),
        )
    return d


if __name__ == "__main__":
    require(
        sha256(RECORDS.read_bytes()).hexdigest()
        == "4621c318f68dcf28ec48e01444dc6a793b231e8de1ee65a22f9f7117634c51da",
        "Recorded answers changed",
    )
    data = [json.loads(s) for s in RECORDS.read_text().splitlines()]
    result = summary(data)
    if sys.argv[1:] == ["--check"]:
        require(result == json.loads(SUMMARY.read_text()), "Changed summary")
        print("Verified the fixed-ending comparison.")
    else:
        print(json.dumps(result, indent=2))
