"""Offline research workflow; network submissions always belong to the caller."""

import json
from pathlib import Path
from . import lab, research, experiments, bridges, ledger
from .providers import exchange, GeminiFiles
from .judge import fingerprint
from .memo import memo


def configure(commands):
    root = commands.add_parser(
        "lab", help="Safety research, behavioural comparisons and appeals"
    )
    modes = root.add_subparsers(dest="mode", required=True)
    for name in (
        "catalog",
        "reciprocal",
        "run",
        "design",
        "contrast",
        "ablate",
        "calibrate",
        "admit",
        "compare",
        "economics",
        "diff",
        "ledger",
        "appeal",
        "import",
        "followup",
        "digest",
    ):
        sub = modes.add_parser(name)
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
            sub.add_argument("--fail", action="store_true")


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
                "Native sender uses fixed limits",
            )
        judges = [
            GeminiFiles(a.cache)
            if name == GeminiFiles.name
            else exchange(
                a.cache, name, max_questions=a.max_questions, max_bytes=a.max_bytes
            )
            for name in names
        ]
        cases = data if isinstance(data, list) else data["cases"]
        ledger.require(not a.memo or judges, "A memo requires a provider")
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
        raise ValueError("Malformed research input") from exc
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return int(
        args.mode == "run"
        and args.fail
        and any(r["status"] != "observed-clear" for r in result["rows"])
    )
