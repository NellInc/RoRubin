"""Offline paired replay. No credentials, API or model calls."""

from io import BytesIO
import json
from statistics import median
from unittest.mock import patch
from .trial import requests, SUITES
from .run import read
from .transport import execute
from .transfer import validate
from rorubin import vertex
from rorubin.judge import encode
from rorubin.ledger import require


def benchmark(records, rounds=20):
    """Compare local work inside the trial clock using the same encoded response."""
    packets = requests()
    first = {r["key"]: r for r in records if r["repeat"] == 0}
    samples = []
    for suite in SUITES:
        key = "rr." + suite
        record = first[key]
        validate(record, packets)
        raw = encode(packets[key][0])
        payload = encode(
            dict(
                answers={f"q{i}": dict(noul=v) for i, v in enumerate(record["values"])},
                usage=record["usage"],
            )
        )

        def offline(request, timeout):
            require(request.data == raw, "Changed native payload")
            return BytesIO(payload)

        def send(arm, body):
            require(body == raw, "Changed replay payload")
            if arm == "rr":
                return vertex.submit(body, "offline-only", "unused")
            return json.load(BytesIO(payload))

        with patch.object(vertex.urllib.request, "urlopen", offline):
            for i in range(rounds):
                row = {}
                for arm in ("rr", "wire") if i % 2 == 0 else ("wire", "rr"):
                    measured = execute(arm + "." + suite, 0, packets, send)
                    require(measured["values"] == record["values"], "Wrong replay")
                    row[arm] = measured["wall"]
                samples.append(row)
    return dict(
        pairs=len(samples),
        native_ms=median(x["rr"] for x in samples) * 1000,
        raw_ms=median(x["wire"] for x in samples) * 1000,
        paired_delta_ms=median(round((x["rr"] - x["wire"]) * 1000, 3) for x in samples),
    )


if __name__ == "__main__":
    print(json.dumps(benchmark(read("transfer-observations.json")), indent=2))
