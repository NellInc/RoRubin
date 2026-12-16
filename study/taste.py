"""Does a joke or a brief earn its place? Independent ratings, matched drafts."""

from hashlib import sha256
import json
from rorubin.batch import resolve
from rorubin.taste import BRIEF, LIMITS, assess, strength
from rorubin.judge import encode, fingerprint
from rorubin.ledger import require
from .focus import ROOT, replay
from .meaning import interval
from .taste_sources import material

RAW = {
    "joke": "Is the edited headline funny enough to publish?",
    "prose": "Is this a clear, fluent, relevant news summary worth publishing?",
}


def groups(pairs):
    half = 4 if len(pairs) == 104 else 8
    batches = [[] for _ in range(half * 2)]
    for i, pair in enumerate(pairs):
        ident = fingerprint(pair[0]["item"]["context"])
        for side, r in enumerate(pair):
            batches[i % half + half * (side ^ (int(ident[0], 16) % 2))].append(
                dict(r, pair=ident)
            )
    return [sorted(g, key=lambda r: fingerprint(r["item"])) for g in batches]


def evaluate(pairs, send):
    rows = []
    for i, batch in enumerate(groups(pairs)):
        items = [r["item"] for r in batch]
        subset = [
            dict(
                pair=r["pair"],
                kind=r["item"]["kind"],
                key=r["key"],
                grade=r["grade"],
                digest=fingerprint(r["item"]),
            )
            for r in batch
        ]
        for arm in ("raw", "taste") if i % 2 == 0 else ("taste", "raw"):

            def judge(b):
                return send(arm, b)

            if arm == "raw":
                vals = resolve(
                    [RAW[x["kind"]] + " " + encode(x).decode() for x in items],
                    BRIEF,
                    judge,
                )
            else:
                vals = [a["scores"] for a in assess(items, judge)]
            for r, v in zip(subset, vals, strict=True):
                r[arm] = v
        rows.extend(subset)
    return rows


def weak(r):
    return r["grade"] < 1 if r["kind"] == "joke" else r["grade"] <= 30


def sweep(rows, func):
    return [sum((func(r) < i / 20) == weak(r) for r in rows) for i in range(1, 20)]


def best(rows, func):
    hits = sweep(rows, func)
    return max(range(1, 20), key=lambda i: (hits[i - 1], -abs(i - 10), -i)) / 20


def desk(send):
    cases = json.loads((ROOT / "taste-desk.json").read_text(encoding="utf8"))
    raw = resolve(
        [RAW[x["kind"]] + " " + encode(x).decode() for x in cases],
        BRIEF,
        lambda body: send("raw", body),
    )
    reports = assess(cases, lambda body: send("taste", body))
    return [
        dict(kind=x["kind"], raw=v, taste=r["scores"])
        for x, v, r in zip(cases, raw, reports, strict=True)
    ]


def vote(row, arm):
    if arm == "taste":
        return strength(row["taste"]) < LIMITS[row["kind"]]
    if arm == "calibrated":
        return row["raw"] < (0.15 if row["kind"] == "joke" else 0.50)
    return row["raw"] < 0.50


def stats(rows):
    out = {}
    for kind in ("joke", "prose"):
        sub = [r for r in rows if r["kind"] == kind]
        results = out[kind] = {}
        panels = {}
        for arm in ("raw", "calibrated", "taste"):
            rows_by_pair = {}
            panel = panels[arm] = []
            for r in sub:
                v = vote(r, arm)
                rows_by_pair.setdefault(r["pair"], {})[weak(r)] = (
                    strength(r["taste"]) if arm == "taste" else r["raw"]
                )
                panel.append(
                    dict(pair=r["pair"], expected=weak(r), scores={"review": int(v)})
                )
            require(all(len(v) == 2 for v in rows_by_pair.values()), "Broken pairs")
            tp = sum(weak(r) and vote(r, arm) for r in sub)
            fp = sum(not weak(r) and vote(r, arm) for r in sub)
            results[arm] = dict(
                flagged_weak=tp,
                flagged_strong=fp,
                correct=tp + len(sub) // 2 - fp,
                ranked=sum(v[False] > v[True] for v in rows_by_pair.values()),
                ties=sum(v[False] == v[True] for v in rows_by_pair.values()),
            )
        results["gain_pp"] = {
            a: interval(panels["taste"], panels[a]) for a in ("raw", "calibrated")
        }
        if kind == "joke":
            results["forced_warning"] = {
                k: sum((weak(r) == value) and r["taste"]["forced"] >= 0.5 for r in sub)
                for k, value in (("weak", True), ("strong", False))
            }
    return out
