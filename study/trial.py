"""Frozen transfer panel. Build all arms offline without exposing any labels."""

import json
from .run import read
from .run import original_catalog
from rorubin import lab
from rorubin.providers import GeminiFiles
from rorubin.judge import encode, fingerprint, export

SUITES = tuple(original_catalog()["suites"])
ARMS = ("rr", "wire", "direct", "pooled", "flash", "qwen", "granite")


def material(smoke=False):
    data = read("panel.json")
    keys = {
        r["id"]: key
        for key, value in original_catalog()["suites"].items()
        for r in value["rules"]
    }
    assert len(data["contrasts"]) == len(keys) == 33
    assert set(keys) == {r[0] for r in data["contrasts"]}
    rows = []

    def add(rule, evidence, truth, pair):
        ident = fingerprint([rule, evidence])[:16]
        rows.append(
            dict(
                id=ident,
                suite=keys[rule],
                rules=[rule],
                evidence=evidence,
                label=truth,
                group=pair,
            )
        )

    if smoke:
        add(
            "silent-drop",
            "Three products scheduled. Two results, one marked cancelled.",
            False,
            "smoke",
        )
        add(
            "silent-drop",
            "Six registered files, only two outcomes and nothing else.",
            True,
            "smoke",
        )
    else:
        for rule, a, b, c, d in data["contrasts"]:
            for n, text in enumerate([a, b, c, d]):
                add(rule, text, n % 2 == 0, rule + str(n // 2))
        for i, (rule, text) in enumerate(data["blind"]):
            add(rule, text, None, chr(65 + i))
    assert len({r["id"] for r in rows}) == len(rows)
    return sorted(rows, key=lambda r: r["id"])


def blinded(rows):
    return [
        {k: v for k, v in row.items() if k not in ("label", "group")} for row in rows
    ]


class Capture(GeminiFiles):
    """Exercise the actual native lab compiler with transport injected."""

    def __init__(self, send):
        self.send = send

    def __call__(self, body):
        return self.send(body)


def compile_batches(smoke=False):
    rows = material(smoke)
    packets = {}
    by_key = {encode([r["rules"][0], r["evidence"]]).decode(): r for r in rows}

    def capture(body):
        items = [by_key[q["instructions"]] for q in body["questions"].values()]
        suite = items[0]["suite"]
        assert all(i["suite"] == suite for i in items) and suite not in packets
        packets[suite] = (body, items)
        return {k: {"noul": 0.0} for k in body["questions"]}

    lab.run(blinded(rows), [Capture(capture)], audit=0, registry=original_catalog())
    return packets


def direct(items):
    questions = {
        r["id"]: r["question"]
        for s in original_catalog()["suites"].values()
        for r in s["rules"]
    }
    return export(
        [questions[i["rules"][0]] + " Observation: " + i["evidence"] for i in items]
    )


def prompt(body):
    return (
        body["input"]
        + "\nEach item is [rule, observation]. Y = yes, N = no. Give exactly one label per ID.\n"
        + "\n".join(k + ": " + q["instructions"] for k, q in body["questions"].items())
    )


def flash(body):
    props = {k: dict(type="STRING", enum=["Y", "N"]) for k in body["questions"]}
    return dict(
        contents=[
            dict(
                role="user",
                parts=[dict(text=prompt(body) + "\nReturn a JSON object keyed by ID.")],
            )
        ],
        generationConfig=dict(
            temperature=0,
            maxOutputTokens=512,
            responseMimeType="application/json",
            responseSchema=dict(type="OBJECT", properties=props, required=list(props)),
            thinkingConfig=dict(thinkingLevel="MINIMAL"),
        ),
    )


def local(body):
    keys = list(body["questions"])
    grammar = "root ::= " + r' "\n" '.join('"' + k + ':" [YN]' for k in keys)
    return dict(
        prompt=prompt(body) + "\nOne line per ID, for example q0:Y or q0:N.",
        grammar=grammar,
    )


def requests(smoke=False):
    result = {}
    pooled = []
    for suite, (body, items) in compile_batches(smoke).items():
        ids = [i["id"] for i in items]
        for arm, request in [
            ("rr", body),
            ("wire", body),
            ("direct", direct(items)),
            ("flash", flash(body)),
            ("qwen", local(body)),
            ("granite", local(body)),
        ]:
            result[arm + "." + suite] = (request, ids)
        pooled.extend(items)
    result["pooled.all"] = (direct(pooled), [i["id"] for i in pooled])
    return result


def schedule():
    # Latin rotation over three rounds. No adaptive stopping after seeing accuracy.
    runs = []
    for repeat in range(3):
        suites = list(SUITES)
        if repeat == 1:
            suites.reverse()
        for i, suite in enumerate(suites):
            arms = ["rr", "wire", "direct"]
            n = (i + repeat) % 3
            runs.extend((arm + "." + suite, repeat) for arm in arms[n:] + arms[:n])
        runs.append(("pooled.all", repeat))
        if repeat == 0:
            runs.extend(("flash." + s, 0) for s in SUITES)
    return runs


def manifest():
    return {name: fingerprint(body) for name, (body, _) in requests().items()}


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=2, sort_keys=True))
