"""Reconstruct the public input selection. Requires the two source files and DuckDB."""

from hashlib import sha256
import re
from rorubin.judge import fingerprint
from rorubin.ledger import require

PINS = {
    "claims.parquet": "35a53b07a01714a097ee65acfd19b51cf0d5d03554add81970fa8116554951b0",
    "jokes.txt": "a451aa5cdd16a913afacc742c9c0bc0c83f5b755874f0eb0641a9e43078529f9",
}


def candidates(path):
    import duckdb

    for cid, claim, es in (
        duckdb.read_parquet(str(path)).project("claim_id,claim,evidences").fetchall()
    ):
        for e in es:
            votes = list(filter(None, e["votes"]))
            if len(votes) >= 2 and len(set(votes)) == 1:
                yield dict(
                    key=[cid, e["evidence_id"]],
                    tag=votes[0],
                    item=dict(purpose="argument", setup=e["evidence"], line=claim),
                )


def claims(path):
    seen = set()
    quota = {"SUPPORTS": 200, "REFUTES": 100, "NOT_ENOUGH_INFO": 100}
    for row in sorted(candidates(path), key=lambda r: fingerprint(r["key"])):
        texts = {
            re.sub(r"\W", "", s.lower())
            for s in (row["item"]["setup"], row["item"]["line"])
        }
        label = row["tag"]
        if not quota[label] or seen & texts:
            continue
        seen.update(texts)
        quota[label] -= 1
        yield dict(row, pair="c" + row["key"][0], dev=quota[label] % 5 == 0)
    require(not any(quota.values()), "Too few claims")


def jokes(path):
    general = (
        path.read_text(encoding="utf8")
        .split("GENERAL CONUNDRUMS\n")[1]
        .split("BIBLICAL CONUNDRUMS")[0]
    )
    pool = []
    for n, part in enumerate(general.split("\n\n")):
        t = " ".join(part.split())
        if re.fullmatch(r"Why [^?]+ like [^?]+\? Because [^?]+\.", t) and len(t) <= 220:
            a, b = t.split("? ")
            pool.append((n, a + "?", b))
    seen = set()
    ordered = []
    for n, a, b in sorted(pool, key=lambda p: fingerprint(p[0])):
        if a in seen or b in seen:
            continue
        seen.update([a, b])
        ordered.append((n, a, b))
    require(len(ordered) >= 96, "Too few riddles")
    for k in range(48):
        block = ordered[k * 2 : k * 2 + 2]
        for i, (n, a, _) in enumerate(block):
            for j, (m, _, b) in enumerate(block):
                yield dict(
                    pair=f"j{k}",
                    dev=k < 8,
                    key=[n, m],
                    tag="print" if i == j else "swap",
                    item=dict(purpose="joke", setup=a, line=b),
                )


def material(folder, dev):
    for name, pin in PINS.items():
        require(
            sha256((folder / name).read_bytes()).hexdigest() == pin,
            "Check the source edition",
        )
    return [
        r
        for r in (*claims(folder / "claims.parquet"), *jokes(folder / "jokes.txt"))
        if r["dev"] == dev
    ]
