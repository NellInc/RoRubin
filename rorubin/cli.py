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

    p = argparse.ArgumentParser(prog="rorubin")
    cmds = p.add_subparsers(dest="cmd", required=True)
    lab_cli.configure(cmds)
    for name in (
        "lint",
        "revise",
        "critique",
        "rank",
        "panel",
        "translate",
        "audit",
        "access",
        "compare",
        "play",
        "replay",
        "test",
    ):
        c = cmds.add_parser(name)
        c.add_argument("source", type=Path)
        if name in ("compare", "replay"):
            c.add_argument("other", type=Path)
        if name in ("rank", "play", "critique", "revise", "panel", "translate"):
            g = c.add_mutually_exclusive_group(required=name in ("critique", "panel"))
            g.add_argument("--cache", type=Path)
            c.add_argument(
                "--provider",
                help="Provider/version for portable decision files (requires --cache)",
            )
            c.add_argument("--max-questions", type=int)
            c.add_argument("--max-bytes", type=int)
            if name == "play":
                g.add_argument("--local", type=Path)
        if name == "critique":
            c.add_argument(
                "--deep",
                action="store_true",
                help="Include editorial mannerisms, evasion and dismissiveness",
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
        if a.cmd in ("lint", "critique")
        else read(a.source)
    )
    if a.cmd == "test":
        print(regression(data))
        return 0
    if a.cmd == "play":
        if a.random and judge:
            p.error("Choose one policy")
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
    elif a.cmd == "revise":
        out = revisions(**data, judge=judge)
    elif a.cmd == "audit":
        out = audit(data)
    elif a.cmd == "access":
        out = accessible(data)
    elif a.cmd == "critique":
        out = critique(data, judge, deep=a.deep)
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
