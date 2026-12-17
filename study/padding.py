"""Matched checks of generic filler against unedited published passages."""

from hashlib import sha256
import json
from pathlib import Path

from rorubin.batch import resolve
from rorubin.judge import encode, fingerprint
from rorubin.ledger import require
from rorubin.voice import (
    BRIEF,
    review_essay,
    second_read,
    verdict,
    WATSON,
    padding,
    unguarded,
    add_opinion,
    DIRECT,
)
from .focus import ROOT
from .voice import CHALLENGE, groups, load, material, reconstruct


def panel(follow=False):
    if follow:
        return followup()
    source = ROOT / "padding-panel.json"
    require(
        sha256(source.read_bytes()).hexdigest()
        == "59863ef55bac1d0ff3c5347e1647de34924f8f1ebd6214d6d13842b12d5a57a6",
        "Changed panel",
    )
    data = json.loads(source.read_text())
    previous = json.loads((ROOT / "voice-panel.json").read_text())
    seen = {x["line_sha"] for r in previous for x in (r, r.get("extra", r))}
    require(
        len(data) == 240
        and all(
            len({r[k] for r in data}) == 240
            for k in ("line_sha", "context_sha", "replacement")
        ),
        "Incomplete panel",
    )
    require(not seen.intersection(r["line_sha"] for r in data), "Repeated target")
    return data


def followup():
    source = ROOT / "padding-followup.json"
    require(
        sha256(source.read_bytes()).hexdigest()
        == "4d005e7f2cb8d7cf541688bbd7c67bfe3bdb43cd2ef2614c1f4b759f26385adc",
        "Changed follow-up",
    )
    data = json.loads(source.read_text())
    both = panel() + data
    require(
        len(data) == 80
        and len({r["line_sha"] for r in both}) == 320
        and len({r["replacement"] for r in both}) == 320,
        "Repeated passage",
    )
    return data


def batches(follow=False):
    size = 4 if follow else 8
    blocks = [[] for _ in range(2 * size)]
    for i, ref in enumerate(panel(follow)):
        shift = int(ref["line_sha"][:6], 16) % 2
        for altered in (False, True):
            blocks[i % size + size * (altered ^ shift)].append((i, altered))
    for block in blocks:
        yield sorted(block, key=fingerprint)


def evaluate(folder, send, follow=False):
    require(CHALLENGE == DIRECT, "Raw control changed")
    data = panel(follow)
    cases = [reconstruct(folder, r) for r in data]
    out = []
    for n, block in enumerate(batches(follow)):
        items = [
            dict(
                kind="prose",
                context=cases[i][0],
                text=data[i]["replacement"] if altered else cases[i][1],
            )
            for i, altered in block
        ]
        for method in ("profile", "raw") if n % 2 == 0 else ("raw", "profile"):
            if method == "raw":
                direct = resolve(
                    [
                        CHALLENGE
                        + " "
                        + encode({"context": x["context"], "text": x["text"]}).decode()
                        for x in items
                    ],
                    BRIEF,
                    lambda b: send("raw", b),
                )
            else:
                passes = iter(("classic", "second"))
                reports = review_essay(
                    items, lambda b: send(next(passes), b), crosscheck=False
                )
        add_opinion(reports, direct)
        for (i, altered), raw, row in zip(block, direct, reports, strict=True):
            out.append(
                dict(
                    index=i,
                    altered=altered,
                    raw=raw,
                    scores=row["scores"],
                    status=row["status"],
                )
            )
    return out


def calibration(folder, send):
    return [
        scores
        for dev, extra in [(True, False), (False, False), (False, True)]
        for batch in groups(material(folder, dev, extra=extra))
        for scores in second_read(
            [r["item"] for r in batch], lambda b: send("check", b)
        )
    ]


def decisions(row):
    s = row["scores"]
    flags = dict(
        raw=row["raw"] >= 0.25,
        raw_half=row["raw"] >= 0.5,
        classic=bool(verdict(s, WATSON)),
        frozen=unguarded(s) or s["gag"] >= WATSON["gag"],
        watson=padding(s) or s["gag"] >= WATSON["gag"],
    )
    require(flags["watson"] == (row["status"] == "review"), "Verdict changed")
    require(
        (flags["raw"] and not flags["watson"]) == (row["status"] == "disagree"),
        "Lost disagreement",
    )
    return flags


PINS = {
    "pilot": "e510251b21f50d95df9a32604e5d0d93397c6e2d86b644ebfc4a325ea5f6938f",
    "larger": "296847d39636e2a45fff6d52753d446cae21bcdfc224e8fb39aa072fdd25d971",
    "confirm": "0816db6fa49f4b4df422a8ff7c25572de676cb7b5f217e1bf5a78aa3662f0783",
    "observations": "3fe802968f555e1eddf74d770d2b3e47f666aaa629911cfe5eb3a46cfcc74f5f",
}
REQUESTS = [
    "e3cb4fe7da14e9b04084a30b84627d766ce7ba4ebb2d4fcb64085d95a9192ea4",
    "12bb006345c54053fec79242982b41e855cc638e26c471f61222ef487b60caa6",
    "8df66aed3647a0879be8c3aebdda1353028ff6a8e55751e487981502a112a616",
]


def counts(rows):
    outputs = {}
    checks = [decisions(r) for r in rows]
    for method in checks[0]:
        flags = [d[method] for d in checks]
        published = sum(f and not r["altered"] for f, r in zip(flags, rows))
        caught = sum(f and r["altered"] for f, r in zip(flags, rows))
        outputs[method] = dict(
            published=published,
            caught=caught,
            missed=len(rows) // 2 - caught,
            correct=len(rows) // 2 - published + caught,
            raw_only_filler=sum(
                not d[method] and d["raw"] and r["altered"]
                for r, d in zip(rows, checks)
            ),
            newly_flagged_original=sum(
                d[method] and not d["classic"] and not r["altered"]
                for r, d in zip(rows, checks)
            ),
        )
    outputs["disagree"] = {
        k: sum(r["status"] == "disagree" and r["altered"] == v for r in rows)
        for k, v in [("filler", True), ("published", False)]
    }
    outputs["uncertain"] = {
        k: sum(r["status"] == "uncertain" and r["altered"] == v for r in rows)
        for k, v in [("filler", True), ("published", False)]
    }
    return outputs


def gains(rows, refs, method):
    import random

    by_essay = {}
    for r in rows:
        d = decisions(r)
        block = by_essay.setdefault(refs[r["index"]]["path"], [0, 0])
        block[0] += 1
        block[1] += int(d["watson"] == r["altered"]) - int(d[method] == r["altered"])

    def difference(sample):
        return sum(b for _, b in sample) * 100 / sum(a for a, _ in sample)

    rng = random.Random(2704)
    blocks = list(by_essay.values())
    draws = sorted(difference(rng.choices(blocks, k=len(blocks))) for _ in range(10000))
    return [round(x, 2) for x in (difference(blocks), draws[249], draws[9749])]


def measure(records, arm):
    batch = [r for r in records if r["_arm"] == arm]
    return dict(
        requests=len(batch),
        questions=sum(len(r["values"]) for r in batch),
        tokens=sum(r["tokens"] for r in batch),
        seconds=round(sum(r["seconds"] for r in batch), 5),
    )


def summary(folder=None):
    from .taste import checked
    from .voice import PINS as old_pins

    for name, pin in PINS.items():
        require(
            sha256((ROOT / f"padding-{name}.jsonl").read_bytes()).hexdigest() == pin,
            "Changed " + name,
        )
    for name in ("voice-scores.jsonl", "voice-panel.json"):
        require(
            sha256((ROOT / name).read_bytes()).hexdigest() == old_pins[name],
            "Changed old data",
        )
    records = load("padding-observations.jsonl")
    require(len(records) == 82, "Incomplete responses")
    result = {}
    original = {r["path"] for r in json.loads((ROOT / "voice-panel.json").read_text())}
    for j, (name, batch) in enumerate(
        [("pilot", records[:10]), ("larger", records[10:58]), ("confirm", records[58:])]
    ):
        rows = load("padding-" + name + ".jsonl")
        follow = j == 2
        if folder:
            actual = checked(
                batch,
                lambda send: calibration(folder, send)
                if j == 0
                else evaluate(folder, send, follow),
                REQUESTS[j],
            )
            require(actual == rows, "Score mapping changed")
        if not j:
            old = load("voice-scores.jsonl")
            development = {}
            for tag in ("published", "extra", "filler", "gag"):
                group = [
                    {**r["voice"], **s}
                    for r, s in zip(old, rows, strict=True)
                    if r["tag"] == tag
                ]
                development[tag] = dict(
                    n=len(group),
                    flags=sum(padding(s) or s["gag"] >= WATSON["gag"] for s in group),
                )
            result[name] = dict(results=development, usage=measure(batch, "check"))
            continue
        refs = panel(follow)
        require(
            [(r["index"], r["altered"]) for r in rows]
            == [pair for group in batches(follow) for pair in group],
            "Changed order",
        )
        require(
            [r["_arm"] for r in batch]
            == ["classic", "second", "raw", "raw", "classic", "second"]
            * (len(batch) // 6),
            "Changed method order",
        )
        clean = [r for r in rows if not refs[r["index"]]["earlier_context"]]
        out = dict(
            pairs=len(refs),
            essays=len({r["path"] for r in refs}),
            results=counts(rows),
            novel_targets=counts(clean),
            novel_pairs=len(clean) // 2,
            gain_pp={m: gains(rows, refs, m) for m in ("raw", "raw_half", "classic")},
            usage={arm: measure(batch, arm) for arm in ("raw", "classic", "second")},
        )
        if not follow:
            out["new_essays"] = counts(
                [r for r in rows if refs[r["index"]]["path"] not in original]
            )
            out["short"] = counts([r for r in rows if r["index"] < 120])
            out["long"] = counts([r for r in rows if r["index"] >= 120])
        result[name] = out
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--sources", type=Path)
    args = parser.parse_args()
    result = summary(args.sources)
    if args.check:
        require(
            result == json.loads((ROOT / "padding-results.json").read_text()),
            "Changed results",
        )
        print("Verified filler checks, disagreements, paired intervals and usage.")
    else:
        print(json.dumps(result, indent=2))
