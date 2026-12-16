"""Inspect the words RoRubin shows readers. No network or file writes."""

import ast
from pathlib import Path
import json
import re
import sys
from rorubin.edit import second_pass
from rorubin.reader import QUESTIONS, review

ROOT = Path(__file__).resolve().parents[1]


def passages():
    for path in sorted([*ROOT.glob("*.md"), *ROOT.glob("study/*.md")]):
        yield str(path.relative_to(ROOT)), 1, path.read_text(encoding="utf-8")
    for path in sorted((ROOT / "rorubin").glob("*.py")):
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and len(node.value.split()) >= 3
            ):
                # Raw strings here contain patterns to find, rather than published copy.
                token = lines[node.lineno - 1].encode()[node.col_offset :]
                if token.lower().startswith((b'r"', b"r'")):
                    continue
                yield str(path.relative_to(ROOT)), node.lineno, node.value
    for filename in ("rorubin/catalog.json", "pyproject.toml"):
        for n, line in enumerate(
            (ROOT / filename).read_text(encoding="utf-8").splitlines(), 1
        ):
            if re.match(
                r'\s*"(question|title|remedy|control|purpose)"', line
            ) or line.startswith("description ="):
                yield filename, n, line


def inspect():
    for path, start, text in passages():
        for issue in second_pass(text)["findings"]:
            yield dict(
                file=path,
                line=start + issue["line"] - 1,
                rule=issue["rule"],
                text=issue["evidence"],
            )


def check(findings):
    # Numbers in result tables and repeated examples often resemble careless edits.
    # Only block new reader warnings in the public introduction and package descriptions.
    for hit in findings:
        if (
            hit["file"] in ("README.md", "pyproject.toml", "rorubin/__init__.py")
            and hit["rule"] in QUESTIONS
        ):
            raise SystemExit(f"Review {hit['file']}:{hit['line']}: {hit['text']}")
    spec = json.loads((ROOT / "examples/reader.json").read_text(encoding="utf-8"))
    rows = review(**spec)["versions"]
    if not any(r["status"] == "review" and r["id"] == "lost-condition" for r in rows):
        raise SystemExit("The side-door edit lost a condition without a warning.")


if __name__ == "__main__":
    findings = list(inspect())
    if sys.argv[1:] == ["--check"]:
        check(findings)
    else:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
