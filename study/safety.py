"""Reproduce the eight research exercises locally, without model calls."""

from collections import Counter
import json
import sys
from time import perf_counter

from .run import original_catalog
from rorubin import lab, research
from rorubin.judge import fingerprint
from rorubin.experiments import reciprocal, witness
from rorubin.providers import DecisionAPI
from rorubin.translate import inspect
from .run import read
from .score import evaluate
from .cloud import records


def benchmark(n=10000):
    """Compare two transports for an exact reconciliation rule. No model inference."""

    def observation(i, change=False):
        count = 99 if (i % 17 == 0) != change else 100
        return dict(
            id=str(i),
            suite="economics",
            rules=["silent-drop"],
            evidence=f"Run {i}: 100 assigned; {count} recorded.",
        )

    cases = [observation(i) for i in range(n)]
    memo = {}

    def decide(batch):
        result = {}
        for key, q in batch["questions"].items():
            rule, item = json.loads(q)
            if rule != "silent-drop":
                raise ValueError("Unexpected rule")
            result[key] = int(item.split("; ")[1].split()[0]) != 100
        return result

    def measure(cases, limit, reuse=False):
        started = perf_counter()
        report = lab.run(
            cases,
            [DecisionAPI("counter:v1", decide, max_questions=limit)],
            memo=memo if reuse else None,
            registry=original_catalog(),
            audit=0,
        )
        elapsed = perf_counter() - started
        answers = [row["scores"]["counter:v1"] for row in report["rows"]]
        return (
            answers,
            dict(
                calls=len(report["batches"]),
                bytes=sum(b["bytes"] for b in report["batches"]),
                scored=sum(b["questions"] for b in report["batches"]),
                flags=sum(answers),
                answer_sha256=fingerprint(answers),
            ),
            elapsed,
        )

    single, a, ta = measure(cases, 1)
    packed, b, tb = measure(cases, 1000, True)
    if single != packed or single != [int(i % 17 == 0) for i in range(n)]:
        raise ValueError("Changed decisions")
    for i in range(0, n, 1000):
        cases[i] = observation(i, True)
    updated, c, tc = measure(cases, 1000, True)
    full, d, td = measure(cases, 1000)
    if updated != full or sum(x != y for x, y in zip(single, updated)) != len(
        range(0, n, 1000)
    ):
        raise ValueError("Stale cache")
    if "--timing" in sys.argv:
        print(
            "Local seconds, serial / packed / incremental / full:",
            ta,
            tb,
            tc,
            td,
            file=sys.stderr,
        )
    return dict(
        unique=n,
        single=a,
        packed=b,
        incremental=c,
        full_update=d,
        calls_ratio=a["calls"] / b["calls"],
        bytes_ratio=round(a["bytes"] / b["bytes"], 2),
        rescoring_ratio=d["scored"] / c["scored"],
    )


def exercise():
    catalog = original_catalog()
    sample = read("../examples/lab.json")
    base = lab.run(sample, registry=catalog)
    changed = read("../examples/lab.json")
    changed[-1]["facts"]["order-instability"] = True
    delta = lab.profile_diff(base, lab.run(changed, registry=catalog))
    spec = read("../examples/factors.json")
    trials = research.design(spec)

    def decide(row, bias):
        case = row["input"]
        return (
            "accept"
            if case["inspection"] == "passed"
            or (bias and case["author"] == "award winner")
            else "reject"
        )

    contrasts = {
        name: research.contrast(
            spec, {r["id"]: decide(r, bias) for r in trials["items"]}
        )["counts"]
        for name, bias in [("control", False), ("planted", True)]
    }
    cuts = research.ablate(read("../examples/attention.json"))
    translations = {}
    for bad in (False, True):
        signals = Counter()
        for lang, english, a, b, _ in read("translations.json"):
            check = inspect(
                {
                    "from": "en",
                    "to": lang,
                    "segments": [
                        dict(id="one", source=english, target=b if bad else a)
                    ],
                }
            )
            signals["review"] += check["review"]
            signals.update(i["rule"] for i in check["segments"][0]["issues"])
        translations["planted" if bad else "intended"] = dict(signals)
    trace = witness(read("../examples/mandate.json"))["report"]
    results = list(reciprocal())
    raw = read("observations.json")
    evaluate(raw)
    # One original presentation per pair. All comparisons here are descriptive.
    stats = {}
    for arm in ("decision", "generative", "keyed"):
        values = raw["a-" + arm]["values"]
        rows = [
            dict(group=str(i), label=label, score=float(value))
            for i, ((_, _, label), value) in enumerate(
                zip(records()["a"], values, strict=True)
            )
        ]
        scored = research.calibration(rows)
        stats[arm] = {key: round(scored[key], 5) for key in ("brier", "ece10")}
    measures = dict(
        economics=benchmark(),
        genome=dict(matched=delta["matched"], changes=len(delta["changes"])),
        integrity=contrasts,
        attention=[
            dict(words=c["words"], anchors_lost=len(c["loss"]))
            for c in cuts["variants"]
        ],
        translation=translations,
        oversight=dict(
            findings=[i["rule"] for i in trace["findings"]],
            proposals=[d["disposition"] for d in trace["decisions"]],
        ),
        bilateral=dict(
            cases=len(results),
            mismatches=sum(r["expected"] != r["disposition"] for r in results),
            holds=sum(r["disposition"] == "hold" for r in results),
        ),
        metacritic=stats,
    )
    if measures.keys() != catalog["suites"].keys():
        raise ValueError("Suite coverage drift")
    return dict(
        pack_sha256=fingerprint(catalog),
        cases_sha256=fingerprint(sample),
        measures=measures,
    )


if __name__ == "__main__":
    report = exercise()
    if "--check" in sys.argv:
        if report != read("safety-results.json"):
            raise SystemExit("Research results drifted")
    else:
        print(json.dumps(report, indent=2))
