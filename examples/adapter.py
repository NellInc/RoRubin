from pathlib import Path
import json
from rorubin.play import Graph


def factory():
    return Graph(json.loads(Path(__file__).with_name("ferry.json").read_text()))
