"""Matched checks of generic filler against unedited published passages."""

from hashlib import sha256
import json
from pathlib import Path

from rorubin.batch import resolve
from rorubin.judge import encode, fingerprint
from rorubin.ledger import require
from rorubin.voice import BRIEF, review_essay, second_read, verdict, WATSON, padding
from .focus import ROOT, replay
from .voice import CHALLENGE, groups, load, material, reconstruct


def panel():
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


def batches():
    blocks = [[] for _ in range(16)]
    for i, ref in enumerate(panel()):
        shift = int(ref["line_sha"][:6], 16) % 2
        for altered in (False, True):
            blocks[i % 8 + 8 * (altered ^ shift)].append((i, altered))
    for block in blocks:
        yield sorted(block, key=fingerprint)


def evaluate(folder, send, smoke=False):
    data = panel()
    cases = [reconstruct(folder, r) for r in data]
    out = []
    for n, block in enumerate(batches()):
        if smoke:
            block = block[:6]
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
                reports = review_essay(items, lambda b: send(next(passes), b))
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
        if smoke:
            break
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
        watson=padding(s) or s["gag"] >= WATSON["gag"],
    )
    require(flags["watson"] == (row["status"] == "review"), "Verdict changed")
    return flags
