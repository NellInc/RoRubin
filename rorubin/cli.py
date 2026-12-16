import argparse
import json
import sys
from pathlib import Path
from .judge import cached, critique, local_model, rank
from .edit import second_pass as review, revisions
from .panel import panel
from .translate import inspect
from .providers import exchange
from .play import (
    audit,
    accessible,
    compare,
    play,
    metrics,
    Graph,
    replay,
    regression,
    PROFILES,
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    try:
        return _main()
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"rorubin: {exc}", file=sys.stderr)
        return 2


def _main():
    from . import lab_cli

    p = argparse.ArgumentParser(
        prog="rorubin",
        description="Playtest games and cut waffle. Compare drafts to catch changes in meaning.",
    )
    cmds = p.add_subparsers(dest="cmd", required=True)
    lab_cli.configure(cmds)
    commands = {
        "taste": "Flag forced humour and copy that earns little space. Supply JSON drafts with kind, context and text.",
        "lint": "Find unclear wording and repetition in a text file.",
        "reader": "Test a draft against a reader's task and compare rewrites.",
        "revise": "Check what a rewrite changed or lost.",
        "critique": "Ask a decision model to review each paragraph.",
        "bollocks": "The B*llocks Test: check whether the argument, joke or analogy makes sense.",
        "rank": "Compare products against required and optional criteria.",
        "panel": "Compare alternatives in both orders for each task.",
        "translate": "Check a translation for changes in meaning or details.",
        "audit": "Find impossible knowledge and broken promises in a story.",
        "access": "Check control labels, contrast and keyboard access.",
        "compare": "Compare two runs of the same game choices.",
        "play": "Play a game graph and record each choice.",
        "replay": "Repeat recorded moves and check the resulting states.",
        "test": "Turn a recorded playthrough into a Python regression test.",
    }
    for name, help_text in commands.items():
        c = cmds.add_parser(name, help=help_text, description=help_text)
        c.add_argument(
            "source",
            type=Path,
            help="UTF-8 draft, or a JSON list for --lines, --direct-fit or --grounded"
            if name == "bollocks"
            else "UTF-8 text file"
            if name in ("lint", "critique")
            else "JSON file with original, reader and task; see examples/reader.json"
            if name == "reader"
            else "JSON input file",
        )
        if name in ("compare", "replay"):
            c.add_argument("other", type=Path)
        if name in (
            "taste",
            "rank",
            "play",
            "critique",
            "bollocks",
            "revise",
            "panel",
            "translate",
            "reader",
        ):
            g = c.add_mutually_exclusive_group(
                required=name in ("critique", "panel", "bollocks", "taste")
            )
            g.add_argument(
                "--cache",
                type=Path,
                help="Read answers here or write requests for review and exit 2.",
            )
            c.add_argument(
                "--provider",
                help="Provider/version for portable decision files (requires --cache)",
            )
            c.add_argument("--max-questions", type=int)
            c.add_argument("--max-bytes", type=int)
            if name == "play":
                g.add_argument("--local", type=Path)
        if name == "taste":
            taste_mode = c.add_mutually_exclusive_group()
            taste_mode.add_argument(
                "--voice",
                choices=["watson", "watson-classic"],
                help="Read the text as the next sentence of a personal essay.",
            )
            taste_mode.add_argument(
                "--bar",
                type=float,
                help="Review below this score (default 0.50). Reuses cached answers.",
            )
        if name == "bollocks":
            mode = c.add_mutually_exclusive_group()
            mode.add_argument(
                "--focus",
                action="store_true",
                help="Check punchlines and inferences while looking for a valid pun or irony.",
            )
            mode.add_argument(
                "--direct-fit",
                action="store_true",
                help="Ask one direct question about the link between setup and line. Same JSON as --lines.",
            )
            mode.add_argument(
                "--grounded",
                action="store_true",
                help="Check evidence for a claim or wordplay in a riddle using one question per item. Same JSON as --lines.",
            )
            mode.add_argument(
                "--lines",
                action="store_true",
                help="Read JSON items with purpose, setup and line. See examples/lines.json.",
            )
            c.add_argument(
                "--defences",
                type=Path,
                help="Read proposed interpretations and plain rewrites from JSON.",
            )
        if name == "critique":
            c.add_argument(
                "--deep",
                action="store_true",
                help="Check jargon, misleading numbers, missing steps and writing habits.",
            )
        if name == "play":
            c.add_argument("--profiles", type=Path)
            c.add_argument("--seeds", type=int, default=1)
            c.add_argument("--limit", type=int, default=12)
            c.add_argument("--random", action="store_true")
        if name in ("audit", "access", "compare", "lint", "translate"):
            c.add_argument("--fail", action="store_true")
    a = p.parse_args()
    if a.cmd == "lab":
        return lab_cli.dispatch(a)
    if a.cmd == "bollocks" and (a.lines or a.grounded or a.direct_fit) and a.defences:
        p.error(
            "--defences takes numbered paragraphs; omit it for --lines, --grounded or --direct-fit."
        )
    judge = None
    limits = {
        k: v
        for k, v in vars(a).items()
        if k in ("max_questions", "max_bytes") and v is not None
    }
    if limits and not a.provider:
        p.error("Custom limits require --provider")
    if getattr(a, "provider", None) is not None:
        if not a.cache:
            p.error("--provider requires --cache")
        judge = exchange(a.cache, a.provider, **limits)
    elif getattr(a, "cache", None):
        judge = cached(a.cache)
    if getattr(a, "local", None):
        judge = local_model(read(a.local))
    data = (
        a.source.read_text(encoding="utf-8")
        if a.cmd in ("lint", "critique", "bollocks")
        else read(a.source)
    )
    if a.cmd == "test":
        print(regression(data))
        return 0
    if a.cmd == "play":
        if a.random and judge:
            p.error("Use --random on its own, without a model or cached judge.")
        profiles = read(a.profiles) if a.profiles else PROFILES
        traces = play(
            lambda: Graph(data),
            profiles,
            range(a.seeds),
            a.limit,
            "random" if a.random else "judge" if judge else "first",
            judge,
        )
        out = dict(metrics=metrics(traces), traces=traces)
    elif a.cmd == "replay":
        traces = read(a.other)["traces"]
        for t in traces:
            replay(lambda: Graph(data), t)
        out = metrics(traces)
    elif a.cmd == "compare":
        out = compare(data, read(a.other))
    elif a.cmd == "rank":
        out = rank(data, judge)
    elif a.cmd == "panel":
        out = panel(data, judge)
    elif a.cmd == "translate":
        out = inspect(data, judge)
    elif a.cmd == "reader":
        from .reader import review as check_reader

        if (
            not isinstance(data, dict)
            or not {"original", "reader", "task"} <= data.keys()
            or data.keys()
            - {"original", "reader", "task", "candidates", "keep", "checks"}
        ):
            p.error(
                "Use original, reader and task, with optional candidates, keep and checks. See examples/reader.json."
            )
        out = check_reader(**data, judge=judge)
    elif a.cmd == "revise":
        out = revisions(**data, judge=judge)
    elif a.cmd == "audit":
        out = audit(data)
    elif a.cmd == "access":
        out = accessible(data)
    elif a.cmd == "taste":
        if a.voice:
            from .voice import review as voice_review, review_essay

            out = (review_essay if a.voice == "watson" else voice_review)(data, judge)
        else:
            from .taste import assess

            out = assess(data, judge, bar=a.bar)
    elif a.cmd == "critique":
        out = critique(data, judge, deep=a.deep)
    elif a.cmd == "bollocks" and (a.lines or a.grounded or a.direct_fit):
        from .connection import audit_lines

        out = audit_lines(
            json.loads(data), judge, grounded=a.grounded, direct_fit=a.direct_fit
        )
    elif a.cmd == "bollocks":
        from .bollocks import review as meaning

        out = meaning(
            data,
            judge,
            defences=read(a.defences) if a.defences else None,
            focus=a.focus,
        )
    else:
        out = review(data)
    print(json.dumps(out, indent=2, ensure_ascii=False, allow_nan=False))
    if a.cmd == "translate":
        return int(a.fail and out["review"] > 0)
    return int(
        getattr(a, "fail", False) and bool(out["findings"] if a.cmd == "lint" else out)
    )


if __name__ == "__main__":
    raise SystemExit(main())
