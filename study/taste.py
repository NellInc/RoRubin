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


def load(name):
    return [
        json.loads(s) for s in (ROOT / name).read_text(encoding="utf8").splitlines()
    ]


PINS = {
    "taste-development-prompts.json": "f1c9a7b16a4133c6d8d33d19f7e0957579702536fc0a29c3d3da07b6524adcf4",
    "taste-development.jsonl": "880702231cae9710d451119f94ece65b0d0c0f8053371ea6ac1b13ed79f1a1e7",
    "taste-observations.jsonl": "cda1f48b47286e6b2add0023b28c48f3645ed93fcf9d88ccef4a2965d24286c3",
    "taste-scores.jsonl": "8bb259de89018d411a1b3af5a79fa7125fb0b1adb03c7a72219fa8a395237de3",
    "taste-desk.json": "5f53181613812bc230883f722faeeb8aa1d1c1ed14e24ba44f27fba3bb40e123",
}


def checked(records, experiment, digest):
    sent = []

    def run(send):
        def capture(arm, body):
            sent.append((arm, body))
            return send(arm, body)

        return experiment(capture)

    rows = replay(records, run)
    require(fingerprint(sent) == digest, "Ordered requests changed")
    return rows


def meter(records):
    result = {}
    for arm in ("raw", "taste"):
        group = [r for r in records if r["_arm"] == arm]
        result[arm] = dict(
            requests=len(group),
            questions=sum(len(r["values"]) for r in group),
            tokens=sum(r["tokens"] for r in group),
            seconds=round(sum(r["seconds"] for r in group), 5),
        )
    return result


def agreement(rows, ratings):
    require(
        len(rows) == len(ratings) == 12 and set(ratings) <= set("KCU"),
        "Use 12 K, C or U ratings.",
    )
    decided = [(r, c == "C") for r, c in zip(rows, ratings) if c != "U"]
    return dict(
        definite=len(decided),
        unclear=ratings.count("U"),
        **{
            arm: sum(vote(r, arm) == cut for r, cut in decided)
            for arm in ("raw", "calibrated", "taste")
        },
    )


def summary(folder=None):
    for name, pin in PINS.items():
        require(
            sha256((ROOT / name).read_bytes()).hexdigest() == pin,
            "Changed study file: " + name,
        )
    dev = load("taste-development.jsonl")
    rows = load("taste-scores.jsonl")
    require(len(rows) == 528 and len(dev) == 208, "Panel size changed")
    for key in ["digest", "pair"]:
        require(
            {r[key] for r in rows}.isdisjoint(r[key] for r in dev),
            "Development overlap",
        )
    data = load("taste-observations.jsonl")
    records, office = data[:32], data[32:]
    for i, r in enumerate(records):
        r["_arm"] = "raw" if i % 4 in (0, 3) else "taste"
        require(len(r["values"]) == (33 if r["_arm"] == "raw" else 99), "Wrong batch")
    if folder:
        pairs = material(folder, False)
        require(
            checked(
                records,
                lambda send: evaluate(pairs, send),
                "4f2630c18ee9ba60d96df4d08464bf9d38b5cb13e79f5ace4895b0fcda76c68c",
            )
            == rows,
            "Score assignment changed",
        )
        require(
            {fingerprint(x["item"]) for pair in material(folder, True) for x in pair}
            == {r["digest"] for r in dev},
            "Development selection changed",
        )
    desk_rows = checked(
        office, desk, "f8c7cb91f291c9b1ee4fba1ad74a4153d036d4e8267d2c6a9d6f6bb39fbef503"
    )
    result = stats(rows)
    for kind in ("joke", "prose"):
        samples = [r for r in dev if r["kind"] == kind]
        threshold = best(samples, lambda r: r["raw"])
        require(threshold == (0.15 if kind == "joke" else 0.5), "Changed raw cutoff")
        result[kind]["raw_bar"] = threshold
        probes = (
            {"smile": "reader", "surprise": "surprise"}
            if kind == "joke"
            else {"standalone": "reader", "point": "point"}
        )
        checks = result[kind]["exploratory_single_scores"] = {}
        for label, key in probes.items():
            bar = best(samples, lambda r: r["alt"][key])
            checks[label] = dict(
                bar=bar,
                correct=sum(
                    (r["taste"][label] < bar) == weak(r)
                    for r in rows
                    if r["kind"] == kind
                ),
            )
    result["joke"]["exploratory_forced_and_review"] = {
        k: sum(
            weak(r) == v and vote(r, "taste") and r["taste"]["forced"] >= 0.5
            for r in rows
            if r["kind"] == "joke"
        )
        for k, v in (("weak", True), ("strong", False))
    }
    result["test_usage"] = meter(records)
    result["desk_usage"] = meter(office)
    result["desk"] = desk_rows
    return result


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument(
        "--ratings", help="Compare 12 K/C/U decisions with the recorded desk scores."
    )
    args = parser.parse_args()
    results = summary(args.sources)
    if args.ratings is not None:
        print(
            json.dumps(
                agreement(results["desk"], args.ratings.strip().upper()), indent=2
            )
        )
    elif args.check:
        require(
            results == json.loads((ROOT / "taste-results.json").read_text()),
            "Taste results changed",
        )
        print("Verified taste scores, calibration, desk replay and paired comparisons.")
    else:
        print(json.dumps(results, indent=2))
