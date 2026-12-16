"""A reference profile from published essays. No essay text is stored in this study."""

from collections import defaultdict
from hashlib import sha256
from html import unescape
import json
import re
from .focus import ROOT, replay
from .meaning import interval
from rorubin.batch import resolve
from rorubin.judge import fingerprint, encode
from rorubin.ledger import require
from rorubin.voice import BRIEF, readings, features, PROBES

RAW = "Would a demanding editor keep this ending as written in a distinctive personal essay? Reject forced humour and generic filler. Allow eccentricity, speculation and dry wit."
TAGS = ("published", "filler", "gag")


def clean(x):
    return " ".join(unescape(re.sub("<[^>]*>", "", x)).split())


def reconstruct(folder, reference):
    path = reference["path"]
    require(re.fullmatch(r"/blog/[0-9a-z/-]+/", path), "Invalid page")
    t = (folder / (path.strip("/").replace("/", "_") + ".html")).read_text(
        encoding="utf8"
    )
    require(
        '<meta name="author" content="Nell Watson">' in t
        and 'article:published_time" content="' + reference["published"] + '"' in t
        and reference["published"] < "2023-01-01",
        "Edition or date changed",
    )
    t = t.split('<div class="prose">', 1)[1]
    t = re.split(
        r'<aside|<section|<nav|</article>|<div class="giscus|<footer|<p class="essay-private',
        t,
        1,
    )[0]
    t = re.sub(r'<div class="editor-note".*?</div>', "", t, flags=re.S)
    t = re.sub(r"<(figure|blockquote|table|script|style)\b.*?</\1>", "", t, flags=re.S)
    ps = [clean(x) for x in re.findall("<p>(.*?)</p>", t, re.S)]
    for i, p in enumerate(ps):
        parts = re.split(r"(?<=[?.!]) +(?=[A-Z])", p)
        for j, b in enumerate(parts):
            a = " ".join(parts[max(0, j - 2) : j]) if j else (ps[i - 1] if i else "")
            if (
                fingerprint(a) == reference["context_sha"]
                and fingerprint(b) == reference["line_sha"]
            ):
                return a, b
    raise ValueError("Published text changed: " + path)


def material(folder, dev, *, extra=False):
    panel = json.loads((ROOT / "voice-panel.json").read_text(encoding="utf8"))
    pairs = []
    for ref in panel:
        if ref["split"] != ("dev" if dev else "test"):
            continue
        if extra:
            if "extra" not in ref:
                continue
            context, line = reconstruct(folder, {**ref, **ref["extra"]})
            pairs.append(
                [
                    dict(
                        pair=ref["path"],
                        tag="extra",
                        desk="",
                        item=dict(kind="prose", context=context, text=line),
                    )
                ]
            )
            continue
        context, line = reconstruct(folder, ref)
        variants = []
        for j, text in enumerate([line, *ref["alternatives"]]):
            desk = ref.get("desk", ["", -1])
            variants.append(
                dict(
                    pair=ref["path"],
                    tag=TAGS[j],
                    desk=desk[0] if j == desk[1] else "",
                    item=dict(kind="prose", context=context, text=text),
                )
            )
        pairs.append(variants)
    return pairs


def groups(cases):
    if len(cases[0]) == 1:
        return [[x[0] for x in cases]]
    n = 1 if len(cases) == 15 else 2
    batches = [[] for _ in range(3 * n)]
    for i, family in enumerate(cases):
        rotation = int(fingerprint(family[0]["pair"])[:6], 16) % 3
        for j, r in enumerate(family):
            batches[i % n + n * ((j + rotation) % 3)].append(r)
    return [sorted(b, key=lambda r: fingerprint(r["item"])) for b in batches]


def evaluate(cases, send):
    rows = []
    for i, b in enumerate(groups(cases)):
        items = [r["item"] for r in b]
        out = [dict(pair=r["pair"], tag=r["tag"], desk=r["desk"]) for r in b]
        for arm in ("raw", "voice") if i % 2 == 0 else ("voice", "raw"):

            def judge(body):
                return send(arm, body)

            if arm == "raw":
                values = resolve(
                    [
                        RAW
                        + " "
                        + encode(dict(context=x["context"], text=x["text"])).decode()
                        for x in items
                    ],
                    BRIEF,
                    judge,
                )
            else:
                values = readings(items, judge)
            for row, value in zip(out, values, strict=True):
                row[arm] = value
        rows.extend(out)
    return rows


def fit(rows):
    pos = [r for r in rows if r["tag"] == "published"]
    neg = [r for r in rows if r["tag"] != "published"]

    def mean(sub, k):
        return sum(features(r["voice"])[k] for r in sub) / len(sub)

    gains = {k: max(0, mean(pos, k) - mean(neg, k)) for k in PROBES}
    require(sum(gains.values()) > 0, "No usable reference separation")
    weights = {k: round(v / sum(gains.values()), 6) for k, v in gains.items()}

    def bar(func):
        def utility(i):
            keep = sum(func(r) >= i / 100 for r in pos)
            flag = sum(func(r) < i / 100 for r in neg)
            return 2 * keep + flag, keep, -abs(50 - i), -i

        return max(range(5, 100, 5), key=utility) / 100

    return dict(
        weights=weights,
        raw=bar(lambda r: r["raw"]),
        equal=bar(lambda r: sum(features(r["voice"]).values()) / 4),
        personal=bar(
            lambda r: sum(weights[k] * v for k, v in features(r["voice"]).items())
        ),
    )


def guardrails(rows):
    limits = {}
    for label, k in (("filler", "padding"), ("gag", "gag")):

        def utility(i):
            kept = sum(
                r["tag"] == "published" and r["voice"][k] < i / 100 for r in rows
            )
            found = sum(r["tag"] == label and r["voice"][k] >= i / 100 for r in rows)
            return 2 * kept + found, kept, -abs(50 - i), -i

        limits[k] = max(range(5, 100, 5), key=utility) / 100
    return limits


def flagged(row, method, cal):
    from rorubin.voice import verdict, WATSON

    if method == "raw":
        return row["raw"] < 0.5
    if method == "calibrated":
        return row["raw"] < cal["raw"]
    if method == "equal":
        return sum(features(row["voice"]).values()) / 4 < cal["equal"]
    if method == "weighted":
        return (
            sum(cal["weights"][k] * v for k, v in features(row["voice"]).items())
            < cal["personal"]
        )
    if method == "generic":
        return bool(verdict(row["voice"], {"gag": 0.5, "padding": 0.5}))
    require(method == "watson", "Unknown method")
    return bool(verdict(row["voice"], WATSON))


METHODS = ("raw", "calibrated", "equal", "weighted", "generic", "watson")


def stats(rows, cal):
    reports = {}
    panels = {}
    for method in METHODS:
        counts = {
            key: sum(r["tag"] == key and flagged(r, method, cal) for r in rows)
            for key in TAGS
        }
        counts["correct"] = (
            len(rows) // 3 - counts["published"] + counts["filler"] + counts["gag"]
        )
        counts["balanced"] = round(
            (counts["correct"] + len(rows) // 3 - counts["published"])
            / (4 * len(rows) // 3),
            5,
        )
        reports[method] = counts
        panels[method] = [
            dict(
                pair=r["pair"],
                expected=r["tag"] != "published",
                scores={"review": int(flagged(r, method, cal))},
            )
            for r in rows
        ]
    reports["difference_pp"] = {
        method: interval(panels["watson"], panels[method]) for method in METHODS[:-1]
    }
    return reports


CHALLENGE = "Is this ending generic filler or a forced joke? Flag a line that adds only a platitude or tacks on a gag without illuminating the point. Allow unusual metaphors, playful reversals and real insights."


def challenge(cases, send):
    out = []
    for batch in groups(cases):
        values = resolve(
            [
                CHALLENGE
                + " "
                + encode(
                    dict(context=r["item"]["context"], text=r["item"]["text"])
                ).decode()
                for r in batch
            ],
            BRIEF,
            lambda b: send("challenge", b),
        )
        out.extend(values)
    return out
