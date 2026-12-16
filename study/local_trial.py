"""Run approved public fixtures using pinned GGUF files on CPU. No downloads."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from time import perf_counter
from .trial import requests
from rorubin.judge import fingerprint

WEIGHTS = {
    "qwen": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    "granite": "ac71e9e32c0bea919b409c5918f69ca74339854b0319c5065e4e9fb6d95c4852",
}
FLAGS = "--offline --device none -ngl 0 --no-kv-offload --no-op-offload --no-warmup --no-display-prompt -t 3 -tb 3 -c 4096 -b 512 -n 200 --temp 0 -s 39 --conversation --single-turn --jinja".split()


def run(name, model, out, smoke):
    digest = hashlib.sha256()
    with model.open("rb") as f:
        for chunk in iter(lambda: f.read(4194304), b""):
            digest.update(chunk)
    if digest.hexdigest() != WEIGHTS[name]:
        raise ValueError("Wrong model")
    out.mkdir(parents=True, exist_ok=True)
    for key, (body, ids) in requests(smoke).items():
        if key.split(".")[0] != name:
            continue
        filename = ("smoke." if smoke else "") + key + ".json"
        dest = out / filename
        if dest.exists():
            continue
        cmd = [
            "llama-completion",
            *FLAGS,
            "-m",
            str(model),
            "-p",
            body["prompt"],
            "--grammar",
            body["grammar"],
        ]
        start = perf_counter()
        response = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = perf_counter() - start
        lines = response.stdout.replace("[end of text]", "").strip().splitlines()
        matches = [re.fullmatch(r"q(\d+):([YN])", line.strip()) for line in lines]
        if (
            response.returncode
            or len(lines) != len(ids)
            or not all(m and int(m[1]) == i for i, m in enumerate(matches))
        ):
            print(
                "Invalid local response",
                key,
                response.returncode,
                repr(response.stdout[:120]),
            )
            raise SystemExit(1)

        def usage(which):
            m = re.search(which + r" +time\s*=.+?/\s*(\d+)", response.stderr)
            return int(m[1]) if m else None

        record = dict(
            key=key,
            repeat=0,
            sha256=fingerprint(body),
            values=[int(m[2] == "Y") for m in matches],
            wall=round(elapsed, 6),
            prompt_tokens=usage("prompt eval"),
            eval_runs=usage(r"(?<!prompt )eval"),
        )
        with dest.open("x") as f:
            json.dump(record, f)
        print(
            key,
            len(ids),
            record["wall"],
            record["prompt_tokens"],
            record["eval_runs"],
            flush=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("name", choices=WEIGHTS)
    cli.add_argument("model", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--smoke", action="store_true")
    args = cli.parse_args()
    run(args.name, args.model, args.out, args.smoke)
