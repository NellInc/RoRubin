"""Recreate matched editorial contrasts using two external groups of readers."""

from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
import re
from zipfile import ZipFile
from rorubin.judge import fingerprint
from rorubin.ledger import require

PINS = {
    "humor.zip": "12a6cbf28c8b698ad80be42a65ac867b57e4c71662eedab607805e167ba791ab",
    "summaries.jsonl": "f0d4166e0cdeb439b387c4449634b067b7e9f721b9ef4c2b722f6b7550d3d6ab",
}


def headlines(path, split):
    with (
        ZipFile(path) as z,
        z.open("semeval-2020-task-7-dataset/subtask-2/" + split + ".csv") as f,
    ):
        rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf8")))
    for r in sorted(rows, key=lambda x: fingerprint(x["id"])):
        pair = []
        for i in "12":
            template = r["original" + i]
            source = re.sub(r"<([^<>]+)/>", r"\1", template)
            text = re.sub(r"<([^<>]+)/>", lambda m: r["edit" + i], template)
            grade = float(r["meanGrade" + i])
            pair.append(
                dict(
                    key=r["id"] + ":" + i,
                    grade=grade,
                    item=dict(kind="joke", context=source, text=text),
                )
            )
        x, y = sorted(pair, key=lambda p: p["grade"])
        if (
            x["grade"] <= 0.6
            and y["grade"] >= 1.4
            and x["item"]["context"] == y["item"]["context"]
        ):
            yield x, y


def summaries(path):
    groups = defaultdict(list)
    for s in path.read_text(encoding="utf8").splitlines():
        r = json.loads(s)
        votes = r["expert_annotations"]
        require(len(votes) == 3, "Changed rating count")
        total = sum(a[k] for a in votes for k in ("relevance", "fluency", "coherence"))
        if 30 < total < 39:
            continue
        groups[r["id"]].append(
            dict(
                key=r["id"] + ":" + r["model_id"],
                grade=total,
                item=dict(kind="prose", context=r["references"][0], text=r["decoded"]),
            )
        )
    for key in sorted(groups, key=fingerprint):
        rows = sorted(groups[key], key=lambda x: fingerprint(x["key"]))
        weak = next((x for x in rows if x["grade"] <= 30), None)
        strong = next((x for x in rows if x["grade"] >= 39), None)
        if weak and strong and weak["item"]["context"] == strong["item"]["context"]:
            yield weak, strong


def material(folder, dev):
    for name, digest in PINS.items():
        require(
            sha256((folder / name).read_bytes()).hexdigest() == digest,
            "Source archive changed",
        )
    seen = set()
    groups = summaries(folder / "summaries.jsonl")
    out = []
    for stage, nj, np in [(True, 80, 24), (False, 200, 64)]:
        for source, n in [
            (headlines(folder / "humor.zip", "dev" if stage else "test"), nj),
            (groups, np),
        ]:
            for a, b in source:
                texts = [a["item"]["context"], a["item"]["text"], b["item"]["text"]]
                keys = {re.sub(r"\W", "", s.casefold()) for s in texts}
                if (
                    len(keys) != 3
                    or keys & seen
                    or any("@" in s or "http" in s for s in texts)
                ):
                    continue
                seen.update(keys)
                if stage == dev:
                    out.append((a, b))
                n -= 1
                if n == 0:
                    break
            require(n == 0, "Too few distinct pairs")
        if stage == dev:
            break
    return out
