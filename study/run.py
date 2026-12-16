"""Generate the tables in the technical note; no network or private inputs."""

from pathlib import Path
import json
import sys
from collections import Counter
from itertools import permutations
from rorubin.play import Graph, play, metrics, replay, audit
from rorubin.judge import local_model, fingerprint
from rorubin.prose import review
from rorubin.edit import second_pass, revisions

D = Path(__file__).parent


def read(name):
    return json.loads((D / name).read_text(encoding="utf-8"))


def original_catalog():
    """Reproduce the study with the exact questions used for the recorded calls."""
    from rorubin import lab

    return lab.pack(
        D / "catalog-v1.json",
        "02e8e93cc1c335da9c413e0980243733964e38ffae9814ed506c6c662c4647a6",
    )


def edit(rows, score):
    counts = Counter()
    for a, b in rows:
        delta = score(b) - score(a)
        counts["correct" if delta > 0 else "wrong" if delta < 0 else "tie"] += 1
    return dict(correct=counts["correct"], wrong=counts["wrong"], tie=counts["tie"])


def run():
    pairs = read("pairs.json")
    out = {"input_sha256": fingerprint(pairs), "prose": {}, "journeys": {}}
    for name, fn in [
        ("signals", lambda x: len(review(x)["findings"])),
        ("revised", lambda x: len(second_pass(x)["findings"])),
        ("length", lambda x: review(x)["words"]),
    ]:
        out["prose"][name] = [edit(group, fn) for group in (pairs[:12], pairs[12:])]
    cases = read("preservation.json")
    out["preservation_sha256"] = fingerprint(cases)
    for name, use_anchor in (("automatic", False), ("explicit", True)):
        counts = Counter()
        for source, short, anchor in cases:
            row = revisions(
                "Keep the conditions",
                source,
                {"cut": short},
                [anchor] if use_anchor else [],
            )["revisions"][0]
            counts[row["status"]] += 1
        out[name] = dict(counts)
    data = read("../examples/ferry.json")
    labelled = read("../examples/local.json")
    out["graph_sha256"] = fingerprint(data)
    out["training_sha256"] = fingerprint(labelled)
    faults = audit(data)
    actions = data["nodes"]["pier"]["actions"]
    for policy in ("first", "random", "judge"):
        all_runs = []
        discoveries = []
        for order in permutations(actions):
            data["nodes"]["pier"]["actions"] = {k: actions[k] for k in order}

            def factory():
                return Graph(data)

            group = play(
                factory,
                {"reader": "Read the letter, reply and board"},
                range(12),
                4,
                policy,
                local_model(labelled),
            )
            paths = set()
            for t in group:
                replay(factory, t)
                paths.add(tuple(s["action"] for s in t["steps"]))
            discoveries.append(sum(tuple(f["path"]) in paths for f in faults))
            all_runs.extend(group)
        m = metrics(all_runs)
        m["witnesses_per_order"] = discoveries
        m["replies"] = sum(
            any(s["action"] == "post" for s in t["steps"]) for t in all_runs
        )
        out["journeys"][policy] = m
    out["findings"] = faults
    return out


if __name__ == "__main__":
    data = run()
    if "--check" in sys.argv:
        if data != read("results.json"):
            raise SystemExit("Study results drifted")
    else:
        print(json.dumps(data, indent=2))
