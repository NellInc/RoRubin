"""Prepare review requests locally. The caller decides whether to send them."""

import json
from pathlib import Path
from . import lab, research, experiments, bridges, ledger
from .providers import exchange, GeminiFiles
from .judge import fingerprint
from .memo import memo


def configure(commands):
    root = commands.add_parser(
        "lab", help="Check model decisions, permissions and appeals."
    )
    modes = root.add_subparsers(dest="mode", required=True)
    commands = {
        "catalog": "List the available checks and when to use them.",
        "reciprocal": "Test whether either person can withdraw permission.",
        "run": "Check a list of cases or a file containing a cases field.",
        "design": "Vary one detail at a time to test its effect.",
        "contrast": "Check which changes affected the answers.",
        "ablate": "Remove each paragraph in turn and show what disappears.",
        "calibrate": "Compare predicted scores with known outcomes.",
        "admit": "Check the evidence and approvals for a proposed rule set.",
        "compare": "Compare judges on cases you set aside before choosing a judge.",
        "economics": "Compare cost, time and confirmed faults found.",
        "diff": "Compare two reports on the same cases.",
        "ledger": "Check a history of permissions, actions and promises.",
        "appeal": "Check who challenged a decision and what changed.",
        "import": "Read a supported tool's exported results.",
        "followup": "List cases that still need evidence or review.",
        "digest": "Calculate a fingerprint of a JSON document.",
    }
    for name, help_text in commands.items():
        sub = modes.add_parser(name, help=help_text, description=help_text)
        if name == "import":
            sub.add_argument("kind", choices=list(bridges.ADAPTERS))
        if name not in ("catalog", "reciprocal"):
            sub.add_argument("source", type=Path)
        if name in ("contrast", "diff"):
            sub.add_argument("other", type=Path)
        if name in ("run", "catalog"):
            sub.add_argument("--pack", type=Path)
            sub.add_argument("--sha256")
        if name == "run":
            sub.add_argument("--cache", type=Path)
            sub.add_argument("--memo", type=Path)
            sub.add_argument("--provider", action="append", default=[])
            sub.add_argument("--max-questions", type=int, default=1000)
            sub.add_argument("--max-bytes", type=int, default=198000)
            sub.add_argument("--vcp", type=Path)
            sub.add_argument("--audit", type=float, default=0.05)
            sub.add_argument("--seed", default="0")
            sub.add_argument(
                "--fail",
                action="store_true",
                help="Exit 1 unless every check has evidence that the failure was absent.",
            )


def execute(a):
    mode = a.mode
    if mode == "catalog":
        registry = lab.pack(a.pack, a.sha256)
        return dict(sha256=fingerprint(registry), pack=registry)
    if mode == "reciprocal":
        return list(experiments.reciprocal())
    data = lab.read(a.source)
    if mode == "run":
        ledger.require(a.cache or not a.provider, "Specify --cache with --provider")
        names = a.provider or ([GeminiFiles.name] if a.cache else [])
        if GeminiFiles.name in names:
            ledger.require(
                (a.max_questions, a.max_bytes) == (1000, 198000),
                "For Gemini files, keep the defaults of 1,000 questions and 198,000 bytes per request.",
            )
        judges = [
            GeminiFiles(a.cache)
            if name == GeminiFiles.name
            else exchange(
                a.cache, name, max_questions=a.max_questions, max_bytes=a.max_bytes
            )
            for name in names
        ]
        cases = data.get("cases") if isinstance(data, dict) else data
        if not isinstance(cases, list) or not all(
            isinstance(case, dict) and {"id", "suite"} <= case.keys() for case in cases
        ):
            hint = (
                " For a history of permissions, use rorubin lab ledger."
                if isinstance(data, dict) and "events" in data
                else ""
            )
            raise ValueError(
                "Expected a list of cases with id and suite, or an object with a cases list. See examples/lab.json."
                + hint
            )
        ledger.require(not a.memo or judges, "Set --cache to use --memo with a judge.")
        with memo(a.memo) as scores:
            return lab.run(
                cases,
                judges,
                registry=lab.pack(a.pack, a.sha256),
                audit=a.audit,
                seed=a.seed,
                profile=bridges.vcp(lab.read(a.vcp)) if a.vcp else None,
                memo=scores,
            )
    if mode == "import":
        return experiments.bridge_cases(a.kind, data)
    if mode == "diff":
        return lab.profile_diff(data, lab.read(a.other))
    if mode == "contrast":
        return research.contrast(data, lab.read(a.other))
    return dict(
        digest=fingerprint,
        ledger=experiments.witness,
        appeal=ledger.adjudicate,
        design=research.design,
        ablate=research.ablate,
        calibrate=research.calibration,
        compare=research.compare_judges,
        economics=research.economics,
        followup=lab.followup,
        admit=lab.admission,
    )[mode](data)


def dispatch(args):
    try:
        result = execute(args)
    except (TypeError, AttributeError, IndexError) as exc:
        raise ValueError(
            "Check that the JSON fields and their types match the example for this lab command."
        ) from exc
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return int(
        args.mode == "run"
        and args.fail
        and any(r["status"] != "observed-clear" for r in result["rows"])
    )
