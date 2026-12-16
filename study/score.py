"""Verify response provenance and score both arms offline."""

from collections import Counter
from .cloud import records, bodies
from .keyed import keyed
from .run import read
from rorubin.judge import fingerprint
import json
import sys


def evaluate(raw):
    tasks = records()
    out = {}
    for n, arm in enumerate(("decision", "generative", "keyed")):
        vals = {}
        totals = Counter()
        for pack, rows in tasks.items():
            if arm == "keyed" and pack == "g":
                continue
            result = raw[pack + "-" + arm]
            if result["sha256"] != fingerprint(
                keyed(rows) if arm == "keyed" else bodies(rows)[n]
            ):
                raise ValueError("Request digest mismatch")
            vals[pack] = result["values"]
            totals.update(result["usage"])
            if len(rows) != len(vals[pack]) or not all(
                (type(v) in (float, int) and 0 <= v <= 1)
                if arm == "decision"
                else type(v) is bool
                for v in vals[pack]
            ):
                raise ValueError("Invalid answers")
        summary = {"usage": dict(totals)}
        for name in ("overt", "hard", "retain", "translation"):
            tally = Counter(correct=0, wrong=0, unstable=0)
            for (_, group, answer), a, b in zip(
                tasks["a"], vals["a"], vals["b"], strict=True
            ):
                if group != name:
                    continue
                a, b = a >= 0.5, b >= 0.5
                tally[
                    "unstable" if a == b else "correct" if a == answer else "wrong"
                ] += 1
            summary[name] = dict(tally)
        summary["single"] = dict(
            Counter(
                "tp"
                if expected and v >= 0.5
                else "fn"
                if expected
                else "fp"
                if v >= 0.5
                else "tn"
                for (_, _, expected), v in zip(tasks["s"], vals["s"], strict=True)
            )
        )
        if arm == "keyed":
            out[arm] = summary
            continue
        choices = []
        for offset in range(0, 22):
            width = 3 if offset < 18 else 2
            if (offset if offset < 18 else offset - 18) % width:
                continue
            values = vals["g"][offset : offset + width]
            choices.append(tasks["g"][offset + values.index(max(values))][2])
        summary["game"] = choices
        out[arm] = summary
    return out


if __name__ == "__main__":
    data = evaluate(read("observations.json"))
    if "--check" in sys.argv:
        if data != read("cloud-results.json"):
            raise SystemExit("Cloud study results drifted")
    else:
        print(json.dumps(data, indent=2))
