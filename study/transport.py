"""Instrument one trial with an explicit caller-provided transport. No implicit API calls."""

from time import perf_counter
import json
from .trial import Capture, blinded, material
from .run import original_catalog
from rorubin import lab
from rorubin.providers import _unique
from rorubin.judge import encode, fingerprint, number


def execute(key, repeat, prepared, send, smoke=False):
    arm, suite = key.split(".")
    body, ids = prepared[key]
    raw = encode(body)
    cases = blinded([r for r in material(smoke) if r["suite"] == suite])
    measurements = []

    def transport(b):
        if b != raw or measurements:
            raise ValueError("Request changed or redundant send")
        t = perf_counter()
        result = send(arm, b)
        measurements.append((perf_counter() - t, result))
        return result

    t0 = perf_counter()
    if arm == "rr":
        native = Capture(lambda request: transport(encode(request))["answers"])
        report = lab.run(cases, [native], audit=0, registry=original_catalog())
        mapped = {r["case"]: r["scores"][native.name] for r in report["rows"]}
        values = [mapped[i] for i in ids]
    elif arm == "flash":
        result = transport(raw)
        candidate = result["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError("Truncated output")
        labels = json.loads(
            candidate["content"]["parts"][-1]["text"], object_pairs_hook=_unique
        )
        if set(labels) != {f"q{i}" for i in range(len(ids))} or not set(
            labels.values()
        ) <= {"Y", "N"}:
            raise ValueError("Invalid labels")
        values = [int(labels[f"q{i}"] == "Y") for i in range(len(ids))]
    elif arm in ("direct", "wire", "pooled"):
        answers = transport(raw)["answers"]
        if set(answers) != set(body["questions"]):
            raise ValueError("Unexpected answer IDs")
        values = [answers[f"q{i}"]["noul"] for i in range(len(ids))]
    else:
        raise ValueError(arm)
    wall = perf_counter() - t0
    transport_s, result = measurements[0]
    if not all(number(v) and 0 <= v <= 1 for v in values):
        raise ValueError("Bad decisions")
    if arm == "rr" and values != [
        result["answers"][f"q{i}"]["noul"] for i in range(len(ids))
    ]:
        raise ValueError("Native mapping regression")
    usage = result["usageMetadata" if arm == "flash" else "usage"]
    usage = {k: v for k, v in usage.items() if type(v) is int}
    return dict(
        key=key,
        repeat=repeat,
        sha256=fingerprint(body),
        values=values,
        wall=round(wall, 6),
        sender=round(transport_s, 6),
        usage=usage,
    )
