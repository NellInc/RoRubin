import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from rorubin.bollocks import TESTS, screen, review
from rorubin.cli import main
from rorubin.judge import fingerprint
from rorubin.providers import DecisionAPI
from study import meaning

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "examples/bollocks.txt").read_text()
DEFENCES = json.loads((ROOT / "examples/defences.json").read_text())


def constant(value, limit=1000):
    return DecisionAPI(
        "test", lambda b: dict.fromkeys(b["questions"], value), max_questions=limit
    )


class MeaningTests(unittest.TestCase):
    def test_known_misses_with_recorded_decision_2_answers(self):
        records = iter(
            json.loads(row)
            for row in (ROOT / "study/meaning-development.jsonl")
            .read_text()
            .splitlines()
        )

        def replay(body):
            row = next(records)
            self.assertEqual(row["sha256"], fingerprint(body))
            self.assertEqual(len(row["values"]), len(body["questions"]))
            return {f"q{i}": {"noul": v} for i, v in enumerate(row["values"])}

        result = review(SAMPLE, replay, defences=DEFENCES)
        self.assertEqual(result["passages"][2]["status"], "disagree")
        defence = result["defences"]["3"]
        self.assertLess(defence["support"]["warrant"], 0.1)
        self.assertEqual(
            defence["comparisons"]["plain"]["coherence"]["preference"], "plain"
        )
        self.assertEqual(
            defence["comparisons"]["plain"]["humour"]["preference"], "abstain"
        )
        old = (
            (ROOT / "tests/test_reader.py")
            .read_text()
            .split('OLD = """')[1]
            .split('"""')[0]
        )
        self.assertEqual(review(old, replay)["passages"][0]["status"], "uncertain")
        self.assertIsNone(next(records, None))

    def test_disagreement_in_both_directions(self):
        for one, eight in [(0.1, 0.8), (0.9, 0.1)]:

            def split(batch):
                score = (
                    one
                    if batch["context"].startswith("Treat each quotation")
                    else eight
                )
                return dict.fromkeys(batch["questions"], score)

            row = review("A test.", DecisionAPI("split", split))["passages"][0]
            self.assertEqual(row["status"], "disagree")
            self.assertEqual(row["direct"], one)
        self.assertEqual(
            review("A test.", constant(0.5))["passages"][0]["status"], "review"
        )

    def test_trial_matches_saved_scores_and_disagreements(self):
        records = [json.loads(r) for r in meaning.RECORDS.read_text().splitlines()]
        summary = meaning.results(records)
        self.assertEqual(summary["eight"]["tp"], 101)
        self.assertEqual(summary["direct"]["correct"], 197)
        self.assertEqual(summary["exploratory"]["control:disagree"], 24)
        records[-1]["values"].pop()
        with self.assertRaises(ValueError):
            meaning.replay(records)

    def test_actual_prompts_and_mapping_with_tiny_batches(self):
        seen = []

        def judge(b):
            seen.extend(b["questions"].values())
            return {
                k: v.startswith(TESTS["earned-wit"]) and '"TARGET":"third"' in v
                for k, v in reversed(list(b["questions"].items()))
            }

        rows = screen(
            ["first", "second", "third"], DecisionAPI("local", judge, max_questions=3)
        )
        self.assertEqual(len(seen), 24)
        self.assertEqual(
            [r["status"] for r in rows], ["no-signal", "no-signal", "review"]
        )
        self.assertEqual(list(rows[2]["questions"]), ["earned-wit"])
        self.assertTrue(any("first" in p and "third" in p for p in seen))

    def test_boundaries_and_bad_scores(self):
        for v, status in [
            (0.349, "no-signal"),
            (0.35, "uncertain"),
            (0.499, "uncertain"),
            (0.5, "review"),
        ]:
            self.assertEqual(screen(["x"], constant(v))[0]["status"], status)
        for v in [float("nan"), 2, -1]:
            with self.assertRaises(ValueError):
                screen(["x"], constant(v))
        with self.assertRaises(ValueError):
            review("  ", constant(0))

    def test_generator_and_independent_order_checks(self):
        seen = []

        def decide(b):
            answers = {}
            for k, p in b["questions"].items():
                seen.append(p)
                if "Is the first better?" in p:
                    pair = json.loads(p.split("Is the first better? ")[1])
                    answers[k] = pair["first"] == DEFENCES["3"]["plain"]
                else:
                    answers[k] = not p.startswith("Is that assumption")
            return answers

        def make(paragraphs, rows):
            self.assertEqual(len(paragraphs), 3)
            self.assertEqual(rows[2]["evidence"], DEFENCES["3"]["quote"])
            return DEFENCES

        result = review(
            SAMPLE,
            constant(0),
            generate=make,
            second_judge=DecisionAPI("other", decide, max_questions=6),
        )
        row = result["defences"]["3"]
        self.assertEqual(len(seen), 20)
        self.assertEqual(row["status"], "review")
        self.assertEqual(row["support"]["warrant"], 0)
        self.assertEqual(row["comparisons"]["plain"]["voice"]["preference"], "plain")
        self.assertEqual(row["comparisons"]["cut"]["voice"]["preference"], "abstain")

    def test_never_prefer_a_position(self):
        for score in [0, 0.4, 0.5, 1]:
            d = review(SAMPLE, constant(score), defences=DEFENCES)["defences"]["3"]
            for pair in d["comparisons"].values():
                self.assertEqual({x["preference"] for x in pair.values()}, {"abstain"})

    def test_stale_or_missing_defence(self):
        for d in [
            {},
            {"0": {}},
            {"4": DEFENCES["3"]},
            {"3": dict(DEFENCES["3"], quote="wrong")},
            {"3": dict(DEFENCES["3"], assumption="")},
        ]:
            with self.assertRaises(ValueError):
                review(SAMPLE, constant(0), defences=d)
        with self.assertRaises(ValueError):
            review(SAMPLE, constant(0), generate=lambda *_: None)

    def test_offline_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = [
                "rorubin",
                "bollocks",
                str(ROOT / "examples/bollocks.txt"),
                "--defences",
                str(ROOT / "examples/defences.json"),
                "--cache",
                directory,
            ]
            for expected in [2, 2, 0]:
                out = StringIO()
                with (
                    patch("sys.argv", argv),
                    redirect_stderr(StringIO()),
                    redirect_stdout(out),
                ):
                    self.assertEqual(main(), expected)
                for req in Path(directory).glob("*.request"):
                    data = json.loads(req.read_text())
                    answers = dict.fromkeys(data["questions"], {"noul": 0.1})
                    req.with_suffix(".answer").write_text(
                        json.dumps(dict(answers=answers))
                    )
            self.assertEqual(len(json.loads(out.getvalue())["passages"]), 3)

    def test_blind_material_and_integrity(self):
        batches = meaning.groups()
        self.assertEqual([len(set(r["pair"] for r in g)) for g in batches], [26] * 8)
        with self.assertRaises(ValueError):
            meaning.replay([])
        with self.assertRaises(ValueError):
            meaning.replay([dict(sha256="wrong")])
        self.assertEqual(
            meaning.metrics(meaning.evaluate(constant(0))["eight"])["pairs"], 0
        )
