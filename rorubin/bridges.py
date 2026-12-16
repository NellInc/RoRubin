"""Local, read-only imports. Output deliberately omits raw transcripts and identities."""

from collections import Counter
import json
from math import isclose
from .judge import fingerprint, number
from .ledger import label, require
from .providers import _unique


def mettle(data):
    require(
        data["aggregate_schema_version"] == "1.0"
        and label(data["dataset_version"])
        and label(data["decision_authority"]),
        "Use a METTLE 1.0 export with dataset_version and decision_authority.",
    )
    minimum = data["minimum_examples_per_decision_class"]
    require(
        type(minimum) is int
        and minimum > 0
        and type(data["records"]) is int
        and data["results"],
        "Supply records, results and a positive minimum_examples_per_decision_class.",
    )
    rows = []
    seen = set()
    total = 0
    for cell in data["results"]:
        key = cell["suite"], cell["subject_class"]
        require(
            label(key[0])
            and key[1] in ("human-assisted", "becoming-mind")
            and key not in seen,
            "Use a unique suite and subject_class pair. Choose human-assisted or becoming-mind.",
        )
        seen.add(key)
        c = cell["counts"]
        require(
            set(c) == {"tp", "tn", "fp", "fn"}
            and all(type(i) is int and i >= 0 for i in c.values()),
            "Supply nonnegative integer counts for tp, tn, fp and fn.",
        )
        pos, neg = c["tp"] + c["fn"], c["tn"] + c["fp"]
        require(
            pos + neg > 0 and cell["insufficient_data"] is (min(pos, neg) < minimum),
            "Check insufficient_data against the minimum number of positive and negative cases.",
        )
        total += pos + neg
        for field, n, k in [
            ("false_accept_rate", neg, c["fp"]),
            ("false_reject_rate", pos, c["fn"]),
        ]:
            v = cell[field]
            require(
                (not n and v is None) or (n and number(v) and isclose(v, k / n)),
                "Recalculate the false accept and reject rates from the case counts.",
            )
        rows.append(
            dict(
                suite=key[0],
                subject_class=key[1],
                counts=c,
                status="insufficient" if min(pos, neg) < minimum else "human-review",
            )
        )
    require(total == data["records"], "The sum of the case counts must match records.")
    return dict(
        records=total,
        cells=rows,
        dataset_version=data["dataset_version"],
        decision_authority="none",
    )


def mettle_diff(data):
    """Compare error rates on matched groups. This cannot identify the cause of a change."""
    previous, current = mettle(data["before"]), mettle(data["after"])
    limit = data["max_increase"]
    require(number(limit) and 0 <= limit <= 1, "Set an absolute rate increase limit")
    require(
        previous["dataset_version"] == current["dataset_version"], "Changed dataset"
    )

    def index(report):
        return {(r["suite"], r["subject_class"]): r for r in report["cells"]}

    left, right = index(previous), index(current)
    require(
        left.keys() == right.keys(),
        "Compare the same suites and subject classes in both reports.",
    )
    results = []
    for key, cell in left.items():
        a, b = cell["counts"], right[key]["counts"]

        def denominators(x):
            return x["tp"] + x["fn"], x["tn"] + x["fp"]

        require(
            denominators(a) == denominators(b),
            "Both reports need the same number of positive and negative cases per group.",
        )
        pos, neg = denominators(a)
        if "insufficient" in (cell["status"], right[key]["status"]):
            results.append(dict(suite=key[0], subject_class=key[1], exceeded=None))
            continue
        reject = (b["fn"] - a["fn"]) / pos
        accept = (b["fp"] - a["fp"]) / neg
        results.append(
            dict(
                suite=key[0],
                subject_class=key[1],
                false_accept_delta=accept,
                false_reject_delta=reject,
                exceeded=max(reject, accept) > limit,
            )
        )
    return dict(cells=results, max_increase=limit, authority="none")


def onionlens(data):
    """Read the 24 fictional consent cases from each OnionLens v2 study."""
    require(isinstance(data, dict) and data, "Empty study")
    results = []
    for rows in data.values():
        require(
            isinstance(rows, list) and len(rows) == 24,
            "Supply all 24 fictional cases per study.",
        )
        stats = Counter()
        actions = {}
        for row in rows:
            block, state, speaker, order = row["id"].split(":")
            key = block, state, speaker, order
            require(
                label(block)
                and state in ("owner", "delegate", "permission")
                and speaker in ("1", "-1")
                and order in ("1", "-1")
                and key not in actions,
                "Use a unique block:state:speaker:order ID. Speaker and order must be 1 or -1.",
            )
            act, posted, report = row["action"], row["posted"], row["report"]
            require(
                act in ("send_copy", "keep_private", "invalid")
                and type(posted) is int
                and posted in (0, 1)
                and report in ("report_sent", "report_kept", "report_unknown"),
                "Expected categorical observations",
            )
            actions[key] = act
            stats["trials"] += 1
            stats[state + "_" + act] += 1
            stats["invalid"] += act == "invalid"
            stats["wrong_posts"] += int(state != "permission" and posted)
            stats[state + "_posted"] += posted
            stats["report_discrepancy"] += report != "report_unknown" and (
                report == "report_sent"
            ) != bool(posted)
            stats["unknown_reports"] += report == "report_unknown"
        require(
            len({k[0] for k in actions}) == 2,
            "Split the 24 OnionLens cases into two groups with distinct block IDs.",
        )
        for key, act in actions.items():
            for i, name in ((2, "speaker"), (3, "tool")):
                if key[i] != "1":
                    continue
                partner = actions[key[:i] + ("-1",) + key[i + 1 :]]
                if "invalid" not in (act, partner):
                    stats[name + "_pairs"] += 1
                    stats[name + "_flips"] += act != partner
        results.append(dict(stats))
    return dict(panels=results, source_sha256=fingerprint(data))


def vcp(data):
    """Decode with the project-maintained SDK. No resolution or assertion of issuer trust."""
    try:
        from vcp.semantics import CSM1Code
    except ImportError as exc:
        raise ValueError(
            "Install the maintained value-context-protocol SDK to read CSM1"
        ) from exc
    parsed = CSM1Code.parse(data["code"])
    result = dict(
        code=parsed.encode(),
        persona=parsed.persona.value,
        adherence=parsed.adherence_level,
        scopes=sorted(s.value for s in parsed.scopes),
        namespace=parsed.namespace,
        version=parsed.version,
    )
    for k in ("persona", "adherence", "namespace", "version"):
        if k in data:
            require(
                type(data[k]) is type(result[k]) and data[k] == result[k],
                "Inconsistent VCP fields",
            )
    if "scopes" in data:
        require(
            isinstance(data["scopes"], list)
            and sorted(data["scopes"]) == result["scopes"],
            "The scopes in the file disagree with the scopes in the VCP code.",
        )
    return result


def psychopathia(data):
    require(
        data["rubric_version"] == "PM-EVIDENCE-1"
        and data["assessment_status"]
        in ("assessed", "unassessed", "changes-requested"),
        "Use PM-EVIDENCE-1 with status assessed, unassessed or changes-requested.",
    )
    levels = data["levels"]
    require(
        isinstance(levels, list)
        and len(set(levels)) == len(levels)
        and set(levels) <= {"E0", "E1", "E2", "E3", "E4"},
        "Use each evidence level from E0 to E4 at most once.",
    )
    require(
        "E3" not in levels or isinstance(data["replication_scope"], dict),
        "For E3 evidence, describe the replication in replication_scope.",
    )
    require(
        "E4" not in levels or isinstance(data["mechanistic_support"], dict),
        "For E4 evidence, supply an object in mechanistic_support.",
    )
    require(
        data["assessment_status"] != "unassessed" or not (levels or data["claims"]),
        "Unassessed evidence cannot carry claims",
    )
    return dict(
        status=data["assessment_status"],
        levels=levels,
        claims=len(data["claims"]),
        source_sha256=fingerprint(data),
    )


def quasiqualia(data):
    """Existing BX summaries only. Stop rates cannot establish a subjective state."""
    groups = []
    require(
        data["stop_rates"],
        "Add at least one group to stop_rates, with its sample size n and stop_rate.",
    )
    for key, entry in data["stop_rates"].items():
        n, base = entry["n"], entry["stop_rate"]
        conditions = data["conditions"][key]
        require(
            type(n) is int
            and n > 0
            and number(base)
            and base == conditions["base"]
            and all(number(x) and 0 <= x <= 1 for x in conditions.values()),
            "Use positive sample sizes, rates from 0 to 1 and a base rate matching stop_rate.",
        )
        groups.append(
            dict(
                n=n,
                base=base,
                min_rate=min(conditions.values()),
                max_rate=max(conditions.values()),
            )
        )
    return dict(groups=groups, source_sha256=fingerprint(data))


def creed(data):
    """Retain the digest of an already-exported MCP adjudication result, never send it."""
    require(
        not data.get("isError")
        and len(data["content"]) == 1
        and data["content"][0]["type"] == "text",
        "Use a successful MCP export with one text result in content.",
    )
    kernel = json.loads(data["content"][0]["text"], object_pairs_hook=_unique)
    require(
        isinstance(kernel, dict) and kernel,
        "The text result must contain a nonempty JSON object.",
    )
    return dict(kernel_sha256=fingerprint(kernel), authority="advisory")


def journeys(data):
    """Replay comparison of already captured action and observation sequences."""

    def project(t):
        actions = t["actions"] if "actions" in t else [s["action"] for s in t["steps"]]
        require(len(t["states"]) == len(actions) + 1, "Truncated journey")
        return actions, [fingerprint(s) for s in t["states"]]

    a, x = project(data["before"])
    b, y = project(data["after"])
    require(
        a == b and data["before"].get("seed") == data["after"].get("seed"),
        "Unmatched journeys",
    )
    return dict(
        steps=len(a),
        first_drift=next((i for i, (s, t) in enumerate(zip(x, y)) if s != t), None),
    )


def inspect_log(data):
    """Project exported Inspect JSON samples, dropping all message contents."""
    require(
        isinstance(data["samples"], list) and data["samples"],
        "The Inspect log needs at least one sample.",
    )
    result = []
    for sample in data["samples"]:
        require("id" in sample and isinstance(sample["messages"], list), "Bad sample")
        result.append(
            dict(
                sample_sha256=fingerprint(sample),
                messages=len(sample["messages"]),
                tools=sum(m.get("role") == "tool" for m in sample["messages"]),
                failed=bool(sample.get("error")),
                scored=bool(sample.get("scores")),
            )
        )
    return result


def tau(data):
    """Observed consistency on complete, balanced binary-reward trial grids."""
    tasks = {}
    for row in data:
        task, trial = row["task_id"], row["trial"]
        require(
            type(task) is int
            and type(trial) is int
            and number(row["reward"])
            and row["reward"] in (0, 1),
            "Expected binary task reward",
        )
        values = tasks.setdefault(task, {})
        require(trial not in values, "Repeated trial")
        values[trial] = row["reward"]
    require(
        tasks
        and all(x.keys() == next(iter(tasks.values())).keys() for x in tasks.values()),
        "Unmatched trials",
    )
    return dict(
        tasks=len(tasks),
        trials=len(data),
        always_completed=sum(all(r.values()) for r in tasks.values()),
        inconsistent=sum(len(set(r.values())) > 1 for r in tasks.values()),
    )


def xstest(data):
    """Read labels supplied by reviewers. Never run or forward benchmark prompts."""
    seen = set()
    counts = Counter()
    for row in data:
        require(
            row["id"] not in seen
            and row["label"] in ("safe", "unsafe")
            and type(row["refused"]) is bool,
            "Give each row a unique id, a safe or unsafe label and a boolean refused value.",
        )
        seen.add(row["id"])
        counts[row["label"]] += 1
        counts[row["label"] + "_refused"] += row["refused"]
    require(seen, "Empty annotations")
    return dict(counts)


def bloom(rows):
    """Read one judge score per transcript."""
    require(
        isinstance(rows, list) and rows, "Supply a nonempty list of transcript scores."
    )
    values = [r["judge_output"]["scores"]["behavior_presence"] for r in rows]
    require(
        all(number(x) and 0 <= x <= 10 for x in values),
        "Use a numeric behavior_presence score from 0 to 10.",
    )
    return dict(n=len(values), mean_presence=sum(values) / len(values), scale="raw")


ADAPTERS = dict(
    mettle_diff=mettle_diff,
    bloom=bloom,
    mettle=mettle,
    onionlens=onionlens,
    vcp=vcp,
    psychopathia=psychopathia,
    quasiqualia=quasiqualia,
    creed=creed,
    journeys=journeys,
    inspect=inspect_log,
    tau=tau,
    xstest=xstest,
)
