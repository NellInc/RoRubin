"""Run after installing rorubin, passing engine name and absolute executable path."""

import sys
from pathlib import Path
from rorubin.engine import Engine
from rorubin.play import play, replay

kind, binary = sys.argv[1:]


def factory():
    return Engine(kind, binary, Path(__file__).parent / kind)


trace = play(factory, {"direct": "Go directly"}, limit=3)[0]
if trace["outcome"] != "win":
    raise RuntimeError(trace)
replay(factory, trace)
print(trace)
