"""Rescore the locked panel, including matched raw controls. No network access."""

from collections import Counter, defaultdict
from math import ceil
from statistics import median
import json
import sys
from .run import read
from .trial import material, requests, blinded, Capture, SUITES, ARMS, schedule
from .run import original_catalog
from rorubin import lab
from rorubin.judge import number, fingerprint, encode
from rorubin.ledger import require

LOCAL = ("qwen", "granite")
REPEATED = ARMS[:4]


def validate(record, packets):
    key = record["key"]
    body, ids = packets[key]
    arm = key.split(".")[0]
    local = arm in LOCAL
    fields = {"key", "repeat", "values", "wall", "sha256"} | (
        {"prompt_tokens", "eval_runs"} if local else {"usage", "sender"}
    )
    require(
        set(record) == fields and type(record["repeat"]) is int, "Unexpected record"
    )
    require(record["sha256"] == fingerprint(body), "Wrong request")
    require(number(record["wall"]) and record["wall"] > 0, "Invalid timing")
    values = record["values"]
    require(
        isinstance(values, list)
        and len(values) == len(ids)
        and all(number(v) and 0 <= v <= 1 for v in values),
        "Incomplete or invalid scores",
    )
    if arm not in REPEATED:
        require(set(values) <= {0, 1}, "Expected hard decisions")
    if local:
        tokens = [record["prompt_tokens"], record["eval_runs"]]
    else:
        require(
            number(record["sender"]) and 0 < record["sender"] <= record["wall"],
            "Invalid send timing",
        )
        u = record["usage"]
        tokens = u.values()
        if arm == "flash":
            require(
                {"promptTokenCount", "totalTokenCount", "candidatesTokenCount"}
                <= u.keys()
                <= {
                    "promptTokenCount",
                    "totalTokenCount",
                    "candidatesTokenCount",
                    "cachedContentTokenCount",
                    "thoughtsTokenCount",
                }
                and u["totalTokenCount"]
                == u["promptTokenCount"]
                + u["candidatesTokenCount"]
                + u.get("thoughtsTokenCount", 0)
                and u.get("cachedContentTokenCount", 0) <= u["promptTokenCount"],
                "Unexpected token counts",
            )
        else:
            require(
                set(u) == {"total_tokens", "total_input_tokens", "total_output_tokens"}
                and u["total_tokens"] == u["total_input_tokens"]
                and u["total_output_tokens"] == 0,
                "Unexpected usage",
            )
    require(all(type(n) is int and n >= 0 for n in tokens), "Invalid token counts")
    return dict(zip(ids, values, strict=True))


def performance(records):
    times = sorted(r["wall"] for r in records)
    n = sum(len(r["values"]) for r in records)
    tokens = Counter()
    for r in records:
        tokens.update(
            r.get("usage") or {k: r[k] for k in ("prompt_tokens", "eval_runs")}
        )
    out = dict(
        calls=len(times),
        items=n,
        seconds=round(sum(times), 6),
        items_s=round(n / sum(times), 3),
        median_s=median(times),
        p95_s=times[ceil(0.95 * len(times)) - 1],
        tokens=dict(tokens),
    )
    if "usage" in records[0]:
        cached = tokens["cachedContentTokenCount"]
        cost = (
            0.1 * tokens["total_input_tokens"]
            + 0.25 * (tokens["promptTokenCount"] - cached)
            + 0.025 * cached
            + 1.5 * (tokens["totalTokenCount"] - tokens["promptTokenCount"])
        )
        out.update(
            usd=round(cost / 1e6, 10),
            outside_sender_ms=round(
                median((r["wall"] - r["sender"]) * 1000 for r in records), 4
            ),
        )
    return out


def signflip(deltas):
    """Exact, two sided; zero clusters cancel from numerator and denominator."""
    dist = Counter({0: 1})
    for delta in deltas:
        if not delta:
            continue
        nxt = Counter()
        for s, n in dist.items():
            nxt[s + delta] += n
            nxt[s - delta] += n
        dist = nxt
    return sum(n for s, n in dist.items() if abs(s) >= abs(sum(deltas))) / sum(
        dist.values()
    )


def compare(a, b):
    require(a.keys() == b.keys(), "Unmatched panel")
    d = [abs(a[i] - b[i]) for i in a]
    return dict(
        n=len(a),
        changed=sum(x != 0 for x in d),
        flips=sum((a[i] >= 0.5) != (b[i] >= 0.5) for i in a),
        review_boundary=sum((a[i] > 0.35) != (b[i] > 0.35) for i in a),
        high_boundary=sum((a[i] >= 0.65) != (b[i] >= 0.65) for i in a),
        max_abs=max(d),
    )


def primary(rows, rr, direct):
    changes = []
    pair = Counter()
    rule = Counter()
    for row in rows:
        i = row["id"]
        name = row["rules"][0]
        d = int((rr[i] >= 0.5) == row["label"]) - int(
            (direct[i] >= 0.5) == row["label"]
        )
        pair[row["group"]] += d
        rule[name] += d
        if d:
            changes.append(dict(id=i, rule=name, delta=d))
    return dict(
        wins=sum(x["delta"] > 0 for x in changes),
        losses=sum(x["delta"] < 0 for x in changes),
        changes=changes,
        p_pair=signflip(list(pair.values())),
        p_rule=signflip(list(rule.values())),
    )


def metrics(rows, scores, critical):
    table = Counter()
    pairs = defaultdict(list)
    suites = {k: 0 for k in SUITES}
    errors = []
    for r in rows:
        truth = r["label"]
        pred = scores[r["id"]] >= 0.5
        table[truth, pred] += 1
        pairs[r["group"]].append(pred == truth)
        suites[r["suite"]] += pred == truth
        if pred != truth:
            errors.append(r["id"])
    tp, fn, tn, fp = [
        table[k] for k in [(True, True), (True, False), (False, False), (False, True)]
    ]
    recall = tp / (tp + fn)
    specificity = tn / (tn + fp)
    return dict(
        correct=tp + tn,
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        recall=recall,
        specificity=specificity,
        precision=tp / (tp + fp) if tp + fp else None,
        balanced_accuracy=(recall + specificity) / 2,
        both=sum(all(v) for v in pairs.values()),
        critical_misses=len(set(errors) & critical),
        suites=suites,
        errors=errors,
    )


def replay(rows, scores, packets):
    def respond(body):
        k = next(
            k for k, (b, _) in packets.items() if k.startswith("rr.") and b == body
        )
        return {f"q{i}": {"noul": scores[j]} for i, j in enumerate(packets[k][1])}

    judge = Capture(respond)
    report = lab.run(blinded(rows), [judge], audit=0, registry=original_catalog())
    require(
        {r["case"]: r["scores"][judge.name] for r in report["rows"]} == scores,
        "Remapped answer",
    )
    return {r["case"]: r["status"] for r in report["rows"]}


def smoke_cost(smokes):
    packets = requests(True)
    require(
        [r["key"] for r in smokes] == [a + ".economics" for a in ARMS if a != "pooled"],
        "Missing smoke test",
    )
    for r in smokes:
        validate(r, packets)
    return round(sum(performance([r]).get("usd", 0) for r in smokes), 10)


def run(records):
    packets = requests()
    rows = material()
    labelled = [r for r in rows if r["label"] is not None]
    human = sorted((r for r in rows if r["label"] is None), key=lambda r: r["group"])
    ratings = read("ratings.json")["ratings"]
    require(
        "".join(r["group"] for r in human) == "ABCDEFGH"
        and len(ratings) == 8
        and set(ratings) <= {"Y", "U", "N"},
        "Human panel",
    )
    expected = schedule() + [(a + "." + s, 0) for a in LOCAL for s in SUITES]
    require(
        [(r["key"], r["repeat"]) for r in records] == expected,
        "Incomplete schedule or wrong order",
    )
    scores = defaultdict(dict)
    for r in records:
        key = (r["key"].split(".")[0], r["repeat"])
        scores[key].update(validate(r, packets))
    require(all(len(v) == 140 for v in scores.values()), "Incomplete pass")
    critical_rules = {
        r["id"]
        for s in original_catalog()["suites"].values()
        for r in s["rules"]
        if r["severity"] == "critical"
    }
    critical = {
        r["id"] for r in labelled if r["label"] and r["rules"][0] in critical_rules
    }
    out = dict(
        panel_sha256=fingerprint(read("panel.json")),
        records_sha256=fingerprint(records),
        critical_n=len(critical),
        ratings=ratings,
        primary=primary(labelled, scores["rr", 0], scores["direct", 0]),
        arms={},
    )
    smokes = read("transfer-smokes.json")
    out["smokes_sha256"] = fingerprint(smokes)
    out["smokes_usd"] = smoke_cost(smokes)
    out["cloud_usd"] = round(sum(performance([r]).get("usd", 0) for r in records), 10)
    for a in ARMS:
        first = scores[a, 0]
        answers = "".join("Y" if first[r["id"]] >= 0.5 else "N" for r in human)
        arm = out["arms"][a] = metrics(labelled, first, critical)
        arm.update(
            human=answers,
            yes_by_suite={
                s: sum(first[r["id"]] >= 0.5 for r in rows if r["suite"] == s)
                for s in SUITES
            },
            agreements=sum(x == y for x, y in zip(answers, ratings)),
            agreements_without_h=sum(
                x == y for x, y in zip(answers[:-1], ratings[:-1])
            ),
            performance=performance(
                [r for r in records if r["key"].startswith(a + ".")]
            ),
        )
        if a in REPEATED:
            arm["drift"] = [compare(first, scores[a, j]) for j in (1, 2)]
            arm["repeat_correct"] = [
                metrics(labelled, scores[a, j], critical)["correct"] for j in (1, 2)
            ]
    out["wire"] = [compare(scores["rr", j], scores["wire", j]) for j in range(3)]
    out["rubric"] = [compare(scores["rr", j], scores["direct", j]) for j in range(3)]
    out["pooling"] = [
        compare(scores["direct", j], scores["pooled", j]) for j in range(3)
    ]
    out["routing"] = []
    for j in range(3):
        states = replay(rows, scores["rr", j], packets)
        out["routing"].append(
            {
                k: dict(Counter(states[i] for i in ids))
                for k, ids in dict(
                    all=states,
                    developer=[r["id"] for r in labelled],
                    critical_positive=critical,
                    positive=[r["id"] for r in labelled if r["label"]],
                ).items()
            }
        )
    return out


if __name__ == "__main__":
    results = run(read("transfer-observations.json"))
    if sys.argv[1:] == ["--check"]:
        require(
            encode(results) == encode(read("transfer-results.json")),
            "Transfer result mismatch",
        )
        print(
            "Verified matched batches, seven arms, every recorded score and derived table."
        )
    else:
        print(json.dumps(results, indent=2, sort_keys=True))
