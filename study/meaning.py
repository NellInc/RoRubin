"""Compile the blind comparison and rescore its recorded provider answers offline."""

from collections import Counter
from pathlib import Path
import json
from hashlib import sha256
import random
import sys
from rorubin.bollocks import TESTS, screen, direct
from rorubin.judge import fingerprint, number, critique
from rorubin.ledger import require

ROOT = Path(__file__).parent
PANEL = ROOT / "meaning-pairs.json"
RECORDS = ROOT / "meaning-observations.jsonl"
ARMS = ("direct", "deep", "eight")


def groups():
    require(
        sha256(PANEL.read_bytes()).hexdigest()
        == "3f58260356df158b5f4110cccd58df6d68b43618eb0a563d806e0effbf11cc0b",
        "Panel digest changed",
    )
    pairs = json.loads(PANEL.read_text(encoding="utf8"))
    require(
        set(pairs) == set(TESTS) and all(len(v) == 13 for v in pairs.values()),
        "Panel changed",
    )
    batches = [[] for _ in range(8)]
    for n, (lens, (setup, bad, good)) in enumerate(
        (k, row) for k in TESTS for row in pairs[k]
    ):
        swap = int(fingerprint(setup)[0], 16) % 2
        for side, end in enumerate((bad, good)):
            item = dict(pair=n, lens=lens, expected=not side, text=setup + " " + end)
            batches[n % 4 + 4 * (side ^ swap)].append(item)
    require(
        len({i["text"] for batch in batches for i in batch}) == 208, "Duplicate item"
    )
    return [sorted(batch, key=lambda r: fingerprint(r["text"])) for batch in batches]


def evaluate(judge):
    report = {a: [] for a in ARMS}
    for i, group in enumerate(groups()):
        texts = [r["text"] for r in group]
        for arm in ARMS[i % 3 :] + ARMS[: i % 3]:
            if arm == "direct":
                raw = direct(texts, judge)
                results = [dict(direct=v) for v in raw]
            elif arm == "deep":
                results = [
                    r["signals"] | r["reader"]
                    for r in critique("\n\n".join(texts), judge, deep=True)
                ]
            else:
                results = [r["scores"] for r in screen(texts, judge, independent=True)]
            require(len(results) == len(group), "Missing item")
            report[arm].extend(dict(r, scores=v) for r, v in zip(group, results))
    return report


def metrics(rows, threshold=0.5):
    counts = Counter()
    correct = Counter()
    for r in rows:
        peak = max(r["scores"].values())
        predicted = peak >= threshold
        counts[
            ("tp" if predicted else "fn")
            if r["expected"]
            else ("fp" if predicted else "tn")
        ] += 1
        correct[r["pair"]] += int(predicted == r["expected"])
        counts["uncertain"] += int(0.35 <= peak < 0.5)
        counts["target"] += int(
            r["expected"] and r["scores"].get(r["lens"], 0) >= threshold
        )
    return dict(
        tp=counts["tp"],
        fn=counts["fn"],
        fp=counts["fp"],
        tn=counts["tn"],
        pairs=sum(v == 2 for v in correct.values()),
        correct=counts["tp"] + counts["tn"],
        uncertain=counts["uncertain"],
        target=counts["target"],
    )


def interval(left, right):
    """Resample whole setups, preserving matched controls and both methods."""

    def totals(rows):
        counts = Counter()
        for r in rows:
            counts[r["pair"]] += int(
                (max(r["scores"].values()) >= 0.5) == r["expected"]
            )
        return counts

    a, b = totals(left), totals(right)
    deltas = [a[k] - b[k] for k in a]
    rng = random.Random(2704)
    draws = sorted(
        sum(rng.choices(deltas, k=len(deltas))) / len(left) for _ in range(10000)
    )
    return [
        round(x * 100, 2) for x in (sum(deltas) / len(left), draws[249], draws[9749])
    ]


def replay(records):
    it = iter(records)

    def score(body):
        r = next(it, None)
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
        return {f"q{i}": {"noul": v} for i, v in enumerate(r["values"])}

    out = evaluate(score)
    require(next(it, None) is None, "Extra request")
    return out


def results(records):
    out = replay(records)
    summary = {a: metrics(out[a]) for a in ARMS}
    for i, arm in enumerate(ARMS):
        calls = [r for n, r in enumerate(records) if (n % 3 + n // 3) % 3 == i]
        summary[arm].update(
            questions=sum(len(r["values"]) for r in calls),
            tokens=sum(r["tokens"] for r in calls),
            seconds=round(sum(r["seconds"] for r in calls), 4),
        )
    summary["by_design"] = {
        k: metrics([r for r in out["eight"] if r["lens"] == k]) for k in TESTS
    }
    summary["eight_minus_direct_pp"] = interval(out["eight"], out["direct"])
    summary["eight_minus_deep_pp"] = interval(out["eight"], out["deep"])
    summary["at_035"] = {k: metrics(v, 0.35)["correct"] for k, v in out.items()}
    summary["at_065"] = {k: metrics(v, 0.65)["correct"] for k, v in out.items()}
    matched = Counter()
    for a, b in zip(out["direct"], out["eight"], strict=True):
        require(a["text"] == b["text"], "Mismatched passages")
        x, y = max(a["scores"].values()) >= 0.5, max(b["scores"].values()) >= 0.5
        matched[
            ("fault" if a["expected"] else "control")
            + ":"
            + ("disagree" if x != y else "both_flag" if x else "neither_flags")
        ] += 1
    summary["exploratory"] = dict(matched)
    return summary


if __name__ == "__main__":
    require(
        sha256(RECORDS.read_bytes()).hexdigest()
        == "326066699c03260248c4374f62f90c3e82b13da0897d47156fe2fba679b804fa",
        "Recorded answers changed",
    )
    records = [json.loads(s) for s in RECORDS.read_text().splitlines()]
    summary = results(records)
    if sys.argv[1:] == ["--check"]:
        require(
            summary == json.loads((ROOT / "meaning-results.json").read_text()),
            "Summary differs",
        )
        print("Verified all responses and recomputed the paired results.")
    else:
        print(json.dumps(summary, indent=2))
