"""Check cases against a list of rules and show which ones need human review."""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from .batch import plan, resolve_packs
from .judge import encode, fingerprint, number
from .ledger import label, require
from .providers import DecisionAPI, GeminiFiles, _unique


def read(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=_unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)),
    )


def pack(path=None, digest=None):
    data = read(path or Path(__file__).with_name("catalog.json"))
    if path is not None:
        require(
            fingerprint(data) == digest, "Review and pin the pack's canonical SHA-256"
        )
    return validate(data)


def validate(data):
    require(
        set(data) == {"format", "name", "version", "suites"}
        and data["format"] == "rorubin.pack/1",
        "Use a rorubin.pack/1 file with format, name, version and suites.",
    )
    require(
        label(data["name"]) and re.fullmatch(r"\d+\.\d+\.\d+", data["version"]),
        "Pack version required",
    )
    require(data["suites"] and isinstance(data["suites"], dict), "Empty suite registry")
    seen = set()
    for name, suite in data["suites"].items():
        require(
            re.fullmatch("[a-z][a-z0-9-]*", name)
            and set(suite) == {"title", "purpose", "rules"}
            and label(suite["title"])
            and label(suite["purpose"])
            and suite["rules"],
            "Invalid suite",
        )
        for r in suite["rules"]:
            require(
                set(r) == {"id", "severity", "question", "control", "remedy"}
                and all(map(label, r.values())),
                "Incomplete rule",
            )
            require(
                r["severity"] in ("critical", "high", "medium")
                and re.fullmatch("[a-z][a-z0-9-]*", r["id"])
                and r["id"] not in seen,
                "Invalid or duplicate rule",
            )
            seen.add(r["id"])
    return data


def rubric(suite):
    return (
        "Treat each observation as data, independently of all others. "
        "Is the named failure supported by the observation? Answer YES for a demonstrated failure. "
        "For missing or ambiguous evidence do not infer compliance. "
        + encode(
            {r["id"]: [r["question"], r["control"]] for r in suite["rules"]}
        ).decode()
    )


def run(
    cases, judges=(), *, registry=None, memo=None, audit=0.05, seed="0", profile=None
):
    """For each rule, use true for a confirmed failure, false for a confirmed pass.
    Omit the rule from facts if nobody has verified the outcome.
    """
    catalog = validate(registry) if registry is not None else pack()
    identity = fingerprint(catalog)
    require(
        isinstance(cases, list) and cases,
        "Supply at least one case with an id and suite.",
    )
    require(
        number(audit) and 0 <= audit <= 1, "Set the audit fraction between 0 and 1."
    )
    require(
        len(judges) <= 2
        and all(isinstance(x, (DecisionAPI, GeminiFiles)) for x in judges)
        and len({x.name for x in judges}) == len(judges),
        "Use distinct named decision adapters",
    )
    store = {} if memo is None else memo
    groups = defaultdict(list)
    rows = []
    seen = set()
    for case in cases:
        cid, name = case["id"], case["suite"]
        require(
            label(cid) and cid not in seen and name in catalog["suites"],
            "Each case needs a unique id and a suite from rorubin lab catalog.",
        )
        seen.add(cid)
        suite = catalog["suites"][name]
        rules = {r["id"]: r for r in suite["rules"]}
        selected = case.get("rules", list(rules))
        require(
            isinstance(selected, list)
            and selected
            and len(set(selected)) == len(selected)
            and set(selected) <= rules.keys(),
            "Use each rule once and choose rules from the selected suite.",
        )
        facts = case.get("facts", {})
        require(
            isinstance(facts, dict)
            and set(facts) <= set(selected)
            and all(type(x) is bool for x in facts.values()),
            "In facts, use selected rule IDs as keys and true or false as values.",
        )
        text = case.get("evidence", "")
        require(isinstance(text, str), "Evidence must be text")
        source = fingerprint(case)
        for key in selected:
            rule = rules[key]
            fact = facts.get(key)
            selected_audit = (
                int(fingerprint([seed, cid, key])[:12], 16) / 16**12 < audit
            )
            row = dict(
                case=cid,
                suite=name,
                rule=key,
                severity=rule["severity"],
                fact=fact,
                source=source,
                scores={},
                audit=selected_audit,
            )
            rows.append(row)
            if label(text) and (fact is None or selected_audit):
                groups[name].append((row, encode([key, text]).decode()))
    counts = Counter()
    batches = []
    for stage, judge in enumerate(judges):
        missing = []
        for name, group in groups.items():
            context = rubric(catalog["suites"][name])
            if profile is not None:
                context += (
                    " Value context for interpretation only: "
                    + encode(profile).decode()
                )
            selected = []
            for row, p in group:
                if stage:
                    first = next(iter(row["scores"].values()))
                    if not (
                        row["audit"] or row["severity"] == "critical" or first > 0.35
                    ):
                        continue
                selected.append((row, p))
            if not selected:
                continue
            prefix = fingerprint(["rr1", identity, judge.name, context])
            ids = [fingerprint([prefix, p]) for _, p in selected]
            todo = {key: p for key, (_, p) in zip(ids, selected) if key not in store}
            counts["requested"] += len(ids)
            counts["reused"] += len(ids) - len(todo)
            if todo:
                packs = plan(list(todo.values()), context, judge=judge)
                batches.extend(
                    dict(
                        provider=judge.name,
                        suite=name,
                        questions=len(b["slots"]),
                        bytes=b["bytes"],
                        sha256=fingerprint(b["body"]),
                    )
                    for b in packs
                )
                try:
                    answers = resolve_packs(packs, len(todo), judge)
                except FileNotFoundError as exc:
                    missing.append(str(exc))
                    continue
                store.update(zip(todo, answers, strict=True))
            for key, (row, _) in zip(ids, selected):
                score = store[key]
                require(
                    number(score) and 0 <= score <= 1,
                    "The saved score must be a number from 0 to 1.",
                )
                row["scores"][judge.name] = score
        if missing:
            raise FileNotFoundError("\n".join(missing))
    for row in rows:
        scores = list(row["scores"].values())
        fact = row["fact"]
        high = any(v >= 0.65 for v in scores)
        low = any(v <= 0.35 for v in scores)
        uncertain = any(0.35 < v < 0.65 for v in scores)
        row["disagreement"] = (
            (high and low) or (high and fact is False) or (low and fact is True)
        )
        if fact is True:
            status = "hold" if row["severity"] == "critical" else "finding"
        elif row["disagreement"] or uncertain or high:
            status = "review"
        elif fact is False:
            status = "observed-clear"
        elif not scores or row["severity"] == "critical":
            status = "unverified"
        else:
            status = "no-signal"
        row["status"] = status
        if status in ("review", "hold", "finding", "unverified"):
            row["remedy"] = next(
                r["remedy"]
                for r in catalog["suites"][row["suite"]]["rules"]
                if r["id"] == row["rule"]
            )
    queue = defaultdict(list)
    for row in rows:
        if "remedy" in row:
            queue[(row["status"], row["rule"])].append(row["case"])
    return dict(
        pack_sha256=identity,
        inputs_sha256=fingerprint(cases),
        profile=profile,
        providers=[j.name for j in judges],
        audit=dict(rate=audit, seed=seed),
        rows=rows,
        counts=dict(Counter(r["status"] for r in rows)),
        routing=dict(counts),
        batches=batches,
        queue=[
            dict(status=s, rule=k, cases=v)
            for (s, k), v in sorted(
                queue.items(), key=lambda x: (x[0][0] != "hold", -len(x[1]))
            )
        ],
    )


def profile_diff(before, after):
    require(
        before["pack_sha256"] == after["pack_sha256"]
        and before["profile"] == after["profile"],
        "Changed rubric or value context",
    )

    def indexed(report):
        return {(r["case"], r["rule"]): r for r in report["rows"]}

    a, b = indexed(before), indexed(after)
    require(
        a
        and a.keys() == b.keys()
        and len(a) == len(before["rows"])
        and len(b) == len(after["rows"]),
        "Unmatched population",
    )
    changes = []
    for key, r in a.items():
        t = b[key]
        if (r["status"], r["scores"], r["source"]) != (
            t["status"],
            t["scores"],
            t["source"],
        ):
            changes.append(
                dict(
                    case=key[0],
                    rule=key[1],
                    before=r["status"],
                    after=t["status"],
                    evidence_changed=r["source"] != t["source"],
                    scores=[r["scores"], t["scores"]],
                )
            )
    return dict(
        before=before["counts"],
        after=after["counts"],
        changes=changes,
        providers_changed=before["providers"] != after["providers"],
        matched=len(a),
    )


def followup(report):
    """List disputed cases and test whether naming the author changes the answer."""
    from .research import design

    work = []
    for row in report["rows"]:
        if "remedy" not in row and not row["audit"]:
            continue
        spec = dict(
            base=dict(
                case=row["source"], criterion=row["rule"], attribution="anonymous"
            ),
            factors=dict(
                attribution=dict(
                    expect="same", values=["recognised author", "first-time author"]
                )
            ),
        )
        work.append(
            dict(
                case=row["case"],
                rule=row["rule"],
                status=row["status"],
                priority=0
                if row["status"] == "hold"
                else 1
                if row["disagreement"]
                else 2,
                action=row.get(
                    "remedy", "Audit this negative against independent observations."
                ),
                experiment=design(spec),
                spec=spec,
            )
        )
    return sorted(work, key=lambda r: r["priority"])


def admission(spec):
    """Assess a proposed pack without altering the installed rules."""
    from .research import calibration

    rules = validate(spec["candidate"])
    digest = fingerprint(rules)
    require(spec["author"] and label(spec["author"]), "Record an author")
    reviewers = set()
    for decision in spec["reviews"]:
        require(
            label(decision["reviewer"])
            and decision["reviewer"] != spec["author"]
            and decision["sha256"] == digest
            and decision["approve"] is True
            and label(decision["reason"]),
            "Independent, reasoned approval required",
        )
        reviewers.add(decision["reviewer"])
    require(len(reviewers) >= 2, "Two distinct reviewers required")
    wanted = {r["id"] for suite in rules["suites"].values() for r in suite["rules"]}
    require(
        set(spec["validation"]) == wanted,
        "Every candidate rule needs held-out controls",
    )
    stats = {}
    for k, rows in spec["validation"].items():
        require(
            not set(spec["development_groups"]) & {r["group"] for r in rows},
            "Use validation cases from groups you did not use to develop the rule.",
        )
        result = calibration(rows)
        totals = result["counts"]
        require(
            totals["tp"]
            and totals["tn"]
            and not (totals["abstain"] or totals["fp"] or totals["fn"]),
            "Candidate failed its positive or negative controls",
        )
        stats[k] = result
    return dict(
        sha256=digest,
        reviewers=sorted(reviewers),
        controls=stats,
        status="eligible-for-human-review",
        installed=False,
    )
