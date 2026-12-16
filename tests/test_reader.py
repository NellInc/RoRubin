"""Editorial regressions from the public README and command line."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from rorubin.edit import second_pass
from rorubin.judge import critique
from rorubin.providers import DecisionAPI
from rorubin.reader import QUESTIONS, drafts, review

ROOT = Path(__file__).resolve().parents[1]
OLD = """**What 1,000× means here.** In the [reproducible local benchmark](study/safety-results.json), 10,000 individual judge calls became 10 batches with identical decisions. Editing ten observations required ten fresh scores. The request payload shrank 12.71×. Elapsed time, provider bills and defect discovery are separate measurements."""
CLEAR = "We checked 10,000 sample records for missing results. Checking them in groups of 1,000 found the same 589 problems as checking them one at a time. When we changed ten records, RoRubin reused the other 9,990 answers."


class ReaderTests(unittest.TestCase):
    def test_table_results_are_not_repetition(self):
        table = (
            "| Raw, direct | 131 | 1 | 0 | 65 |\n| Raw, pooled | 131 | 1 | 0 | 65 |\n"
        )
        self.assertFalse(second_pass(table)["findings"])
        text = (
            table
            + "| A game-changing product | 15 | 6 |\nAt the end of the day, go home."
        )
        findings = second_pass(text)["findings"]
        self.assertEqual(
            [(f["rule"], f["line"]) for f in findings], [("hype", 3), ("waffle", 4)]
        )

    def test_overclaim_and_control(self):
        self.assertIn("numerical-theatre", second_pass(OLD)["counts"])
        for t in [
            CLEAR,
            "> " + OLD,
            "Missed 7 out of 10 cases.",
            "Use the \x60100×\x60 objective.",
            "A 2×4 board.",
        ]:
            self.assertFalse(second_pass(t)["findings"], t)
        for name, t in zip(
            QUESTIONS,
            [
                "The behavioural genome",
                "A powerful suite of features",
                "Perform a comparison of the drafts.",
                "Faster by 50x.",
                "Proceed accordingly.",
            ],
            strict=True,
        ):
            self.assertIn(name, second_pass(t)["counts"])

    def test_deep_keeps_existing_scores(self):
        def judge(b):
            return {
                k: q.endswith("numerical-theatre") for k, q in b["questions"].items()
            }

        result = critique(OLD, DecisionAPI("demo", judge), deep=True)[0]
        self.assertEqual(set(result["reader"]), set(QUESTIONS))
        self.assertEqual(result["reader"]["numerical-theatre"], 1)
        self.assertEqual(len(result["signals"]), 17)
        quiet = DecisionAPI("quiet", lambda b: dict.fromkeys(b["questions"], 0))
        result = critique(OLD, quiet, deep=True)[0]
        self.assertEqual(result["reader"]["numerical-theatre"], 0)
        self.assertIn(
            "numerical-theatre", {w["rule"] for w in result["reader_warnings"]}
        )

    def test_generation_and_protection(self):
        self.assertEqual(list(drafts("Use \x60prior to\x60 in the example.")), [])
        self.assertEqual(
            list(drafts("Prior to boarding, check the gate.")),
            ["Before boarding, check the gate."],
        )
        r = review(
            "Ask for ID.",
            "Usher",
            "Check entry",
            generate=lambda brief, t: ["Ask.", "Ask.", t],
            keep=["ID"],
        )
        self.assertEqual([v["status"] for v in r["versions"]], ["source", "blocked"])
        self.assertFalse(r["judged"])

    def test_judge_blinded_both_orders_and_local_guards(self):
        seen = []

        def judge(batch):
            self.assertNotIn('"expected"', json.dumps(batch))
            self.assertNotIn("secret-name", str(batch))
            self.assertNotIn("discarded", str(batch))
            scores = {}
            for k, q in reversed(list(batch["questions"].items())):
                op, a, b = json.loads(q)
                if op == "First better?":
                    seen.append((a, b))
                scores[k] = int(op == "First better?" and a != "Show ID.")
            return scores

        def trial(**kw):
            return review(
                "Show ID.",
                "Guest",
                "Enter",
                keep=["ID"],
                candidates={
                    "secret-name": "Present ID.",
                    "skip": "discarded",
                    "extra": "Show ID twice, in 2 places.",
                },
                judge=DecisionAPI("demo", judge, max_questions=3),
                **kw,
            )["versions"]

        rows = trial()
        self.assertIn(("Present ID.", "Show ID."), seen)
        self.assertIn(("Show ID.", "Present ID."), seen)
        self.assertEqual(rows[1]["preference"], "revision")
        self.assertEqual(rows[2]["status"], "blocked")
        self.assertEqual(rows[3]["preference"], "withheld")
        rows = trial(checks=[{"claim": "Ask for ID", "expected": True}])
        self.assertFalse(rows[1]["checks"][0]["passed"])
        self.assertEqual(rows[1]["preference"], "withheld")

    def test_abstain_and_unknown(self):
        for score in [1, 0, 0.5]:
            v = review(
                "Stop.",
                "Driver",
                "Park",
                candidates={"x": "Halt."},
                judge=DecisionAPI(
                    "test", lambda b: dict.fromkeys(b["questions"], score)
                ),
            )["versions"][1]
            self.assertEqual(v["preference"], "abstain")
        v = review(
            "Stop.",
            "Driver",
            "Park",
            candidates={"x": "Halt."},
            checks=[dict(claim="Go", expected=False)],
            judge=DecisionAPI("test", lambda b: dict.fromkeys(b["questions"], 0.5)),
        )["versions"][1]
        self.assertIsNone(v["checks"][0]["answer"])
        self.assertEqual(v["preference"], "withheld")

    def test_command_line(self):
        def cli(*args):
            return subprocess.run(
                [sys.executable, "-B", "-m", "rorubin.cli", *args],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )

        r = cli("reader", "examples/reader.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        versions = json.loads(r.stdout)["versions"]
        self.assertEqual(versions[2]["status"], "review")
        self.assertEqual(versions[3]["id"], "draft-1")
        self.assertIn("Compare drafts", cli("--help").stdout)
        r = cli("lab", "run", "examples/mandate.json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("rorubin lab ledger", r.stderr)
