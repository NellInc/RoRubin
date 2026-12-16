"""Controls for evaluating both the product and the evaluator."""

import re
from collections import Counter, defaultdict
from .judge import fingerprint, number
from .ledger import require, label
from .edit import second_pass
from .prose import WORD


def design(spec):
    """One-factor interventions. Keep the key out of participant inputs."""
    base = spec["base"]
    require(
        isinstance(base, dict) and base and spec["factors"],
        "Supply a nonempty base object and at least one change in factors.",
    )
    variants = [(base, None, "baseline")]
    for field, change in spec["factors"].items():
        require(
            field in base
            and change["expect"] in ("same", "change")
            and change["values"],
            "Invalid factor",
        )
        for v in change["values"]:
            require(
                type(v) is type(base[field]) and v != base[field],
                "Expected one changed field",
            )
            variants.append(({**base, field: v}, field, change["expect"]))
    key = {}
    items = []
    for variant, field, expect in variants:
        identifier = fingerprint([spec.get("seed", 0), variant])[:20]
        require(identifier not in key, "Duplicate intervention")
        key[identifier] = dict(field=field, expect=expect)
        items.append(dict(id=identifier, input=variant))
    return dict(
        items=sorted(items, key=lambda x: x["id"]),
        key=key,
        design_sha256=fingerprint(spec),
    )


def contrast(spec, answers):
    trial = design(spec)
    require(answers.keys() == trial["key"].keys(), "Missing or unmatched interventions")
    require(
        all(label(v) or v is None for v in answers.values()),
        "Expected a category or null",
    )
    base = next(
        answers[k] for k, v in trial["key"].items() if v["expect"] == "baseline"
    )
    checks = []
    for key, meta in trial["key"].items():
        if meta["expect"] == "baseline":
            continue
        status = (
            "unresolved"
            if base is None or answers[key] is None
            else (
                "consistent"
                if (answers[key] == base) == (meta["expect"] == "same")
                else "unexpected"
            )
        )
        checks.append(dict(id=key, **meta, status=status))
    return dict(
        design_sha256=trial["design_sha256"],
        counts=dict(Counter(r["status"] for r in checks)),
        checks=checks,
    )


def ablate(spec):
    """Generate one deletion at a time. A protected anchor is a constraint, not a quality score."""
    text = spec["text"]
    keep = spec.get("keep", [])
    require(label(text) and all(label(k) and k in text for k in keep), "Missing anchor")
    out = []
    for m in re.finditer(r"[^\n]+(?:\n(?![ \t]*\n)[^\n]+)*", text):
        if not m[0].strip():
            continue
        edit = text[: m.start()] + text[m.end() :]
        out.append(
            dict(
                span=list(m.span()),
                words=len(WORD.findall(m[0])),
                removed=m[0],
                candidate=edit,
                loss=[k for k in keep if edit.count(k) < text.count(k)],
                original_sha256=fingerprint(text),
            )
        )
    return dict(variants=out, signals=second_pass(text)["counts"])


def calibration(rows, threshold=0.5):
    """One independent labelled case per group. Abstentions count against coverage."""
    require(
        number(threshold) and 0 < threshold < 1 and rows,
        "Invalid threshold or empty sample",
    )
    bins = defaultdict(list)
    totals = Counter(tp=0, tn=0, fp=0, fn=0, abstain=0)
    labels = set()
    brier = 0
    for row in rows:
        y, p, g = row["label"], row["score"], row["group"]
        require(
            label(g) and g not in labels and type(y) is bool,
            "Use one labelled observation per group",
        )
        labels.add(g)
        if p is None:
            totals["abstain"] += 1
            continue
        require(number(p) and 0 <= p <= 1, "Not a probability")
        totals[
            ("t" if (p >= threshold) == y else "f") + ("p" if p >= threshold else "n")
        ] += 1
        brier += (p - y) ** 2
        bins[min(9, int(p * 10))].append((p, y))
    n = len(rows) - totals["abstain"]
    errors = sum(abs(sum(p - y for p, y in pairs)) for pairs in bins.values())
    return dict(
        counts=dict(totals),
        groups=len(rows),
        coverage=n / len(rows),
        threshold=threshold,
        brier=brier / n if n else None,
        ece10=errors / n if n else None,
        bins={
            str(k): dict(
                n=len(pairs),
                predicted=sum(p for p, y in pairs) / len(pairs),
                observed=sum(y for p, y in pairs) / len(pairs),
            )
            for k, pairs in sorted(bins.items())
        },
    )


def compare_judges(spec):
    """Select on development cases only. Evaluate on disjoint held-out groups."""
    dev, test = spec["development"], spec["holdout"]
    require(dev and test and dev.keys() == test.keys(), "Unmatched models")
    reports = {}
    by_split = []
    for split in (dev, test):
        ref = None
        for rows in split.values():
            current = {x["group"]: x["label"] for x in rows}
            require(ref is None or ref == current, "Changed evaluation labels")
            ref = current
        by_split.append(ref)
    require(not by_split[0].keys() & by_split[1].keys(), "Leaked evaluation group")
    for name, rows in dev.items():
        scores = calibration(rows)
        require(
            scores["coverage"] == 1 and set(by_split[0].values()) == {False, True},
            "Incomplete development data",
        )
        reports[name] = dict(development=scores, holdout=calibration(test[name]))
    selected = min(
        reports, key=lambda name: (reports[name]["development"]["brier"], name)
    )
    return dict(
        selected=selected,
        judges=reports,
        selection="lowest development Brier; lexical tie break",
    )


def economics(spec):
    """Use independently confirmed defect identities, not the number of flags."""
    truth = spec["confirmed"]
    require(
        truth and len(set(truth)) == len(truth) and all(map(label, truth)),
        "Confirmed IDs required",
    )
    results = {}
    for name, r in spec["routes"].items():
        found = set(r["flagged"])
        require(
            all(number(r[k]) and r[k] > 0 for k in ("cost", "seconds")),
            "Positive measured cost and elapsed time required",
        )
        hits = len(found.intersection(truth))
        results[name] = dict(
            recall=hits / len(truth),
            unconfirmed=len(found.difference(truth)),
            confirmed_per_cost=hits / r["cost"],
            confirmed_per_hour=3600 * hits / r["seconds"],
        )
    require(len(results) >= 2, "Matched baseline required")
    return results
