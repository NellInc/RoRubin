from pathlib import Path
import json
import sys
import unittest
from tempfile import TemporaryDirectory

from rorubin.edit import revisions, second_pass
from rorubin.judge import rank, local_model, cached, export, scores, critique
from rorubin.play import (
    Graph,
    play,
    replay,
    audit,
    metrics,
    regression,
    compare,
    accessible,
)

ROOT = Path(__file__).resolve().parents[1]


def example(filename):
    return json.loads((ROOT / "examples" / (filename + ".json")).read_text())


class Editing(unittest.TestCase):
    def test_offsets_and_code(self):
        text = "α\n> game-changing\n\x60in order to\x60\nIn order to proceed."
        report = second_pass(text)
        self.assertEqual(report["counts"], {"padding": 1})
        hit = report["findings"][0]
        self.assertEqual(text[hit["start"] : hit["end"]], "In order to")
        self.assertEqual(hit["line"], 4)
        self.assertFalse(second_pass(text, [(hit["start"], hit["end"])])["findings"])

    def test_distinct_facts(self):
        for sentence in (
            "The van arrives at gate 3 at seven. The van arrives at gate 4 at seven.",
            "We can go through the gate before dark. We can go through the gate after dark.",
        ):
            self.assertFalse(second_pass(sentence)["findings"])

    def test_echo(self):
        self.assertIn(
            "echo",
            second_pass("The last train leaves the platform at noon. " * 2)["counts"],
        )

    def test_contract(self):
        result = revisions(**example("revisions"))
        self.assertEqual(
            [r["status"] for r in result["revisions"]],
            ["blocked", "review", "candidate"],
        )

    def test_position_bias(self):
        result = revisions(
            **example("revisions"),
            judge=lambda p: {k: {"noul": 0.99} for k in p["questions"]},
        )
        self.assertEqual(result["revisions"][-1]["preference"], "abstain")

    def test_cuts(self):
        def evaluate(p):
            self.assertEqual(len(p["questions"]), 6)
            return {k: {"noul": 0.5} for k in p["questions"]}

        self.assertEqual(len(critique("A.\n\nB.", evaluate)), 2)


class Decision(unittest.TestCase):
    def test_panel_preserves_dissent_and_excludes_vetoed_items(self):
        from rorubin.panel import panel

        def disagree(payload):
            self.assertEqual(len(payload["questions"]), 4)
            self.assertNotIn("90,", str(payload))
            return {f"q{i}": {"noul": v} for i, v in enumerate([0.9, 0.1, 0.1, 0.9])}

        report = panel(example("kettle"), disagree)
        self.assertIsNone(report["unanimous"])
        self.assertEqual(
            [r["winner"] for r in report["comparisons"][0]["lenses"]],
            ["quiet", "plain"],
        )

    def test_amount_is_not_a_prefix(self):
        for label in ("Pay £140", "Pay £14.50", "Pay £14 plus £5"):
            spec = example("label")
            spec["candidates"]["b"]["text"] = label
            self.assertIsNone(rank(spec)["selection"])

    def test_gate(self):
        spec = example("kettle")
        self.assertEqual(rank(spec)["selection"], "quiet")
        spec["candidates"]["quiet"]["auto_off_verified"] = 1
        self.assertEqual(rank(spec)["selection"], "plain")
        spec["candidates"]["plain"]["auto_off_verified"] = False
        self.assertIsNone(rank(spec)["selection"])

    def test_tie(self):
        spec = example("label")
        self.assertEqual(rank(spec)["selection"], "b")
        spec["candidates"]["d"] = dict(text="Pay £14 fee", readable=True)
        self.assertIsNone(rank(spec)["selection"])
        self.assertEqual(
            rank(
                spec,
                lambda p: {
                    key: {
                        "noul": 0.8
                        if '"first":{"readable":true,"text":"Pay £14 now"}'
                        in q["instructions"]
                        else 0.1
                    }
                    for key, q in p["questions"].items()
                },
            )["selection"],
            "b",
        )

    def test_invalid_judgements(self):
        for val in [True, -1, 2, float("nan"), None]:
            with self.assertRaises(ValueError):
                scores(["a"], lambda p: {"q0": {"noul": val}})
        with self.assertRaises(ValueError):
            scores(["a"], lambda p: {})
        with self.assertRaises(ValueError):
            export(["x"] * 1001)

    def test_no_network(self):
        with TemporaryDirectory() as tmp:
            provider = cached(Path(tmp))
            with self.assertRaises(FileNotFoundError):
                scores(["a"], provider)
            (req,) = Path(tmp).glob("*.request")
            req.with_suffix(".answer").write_text('{"answers":{"q0":{"noul":0.1}}}')
            self.assertEqual(scores(["a"], provider), [0.1])
            with self.assertRaises(FileNotFoundError):
                scores(["b"], provider)


class Journeys(unittest.TestCase):
    def setUp(self):
        self.model = example("ferry")
        self.factory = lambda: Graph(self.model)

    def test_audit(self):
        self.assertEqual(
            {x["rule"] for x in audit(self.model)}, {"unknown-fact", "broken-promise"}
        )
        self.assertFalse(audit(example("steps")))

    def test_other_issues(self):
        n = self.model["nodes"]
        n["letter"]["learn"].append("!address")
        n["letter"]["actions"]["again"] = n["letter"]["actions"]["board"]
        n["unused"] = {"end": "loss"}
        n["home"] = {}
        self.assertTrue(
            {"dead-end", "same-destination", "contradiction", "unreachable-ending"}
            <= {e["rule"] for e in audit(self.model)}
        )

    def test_replay(self):
        run = play(self.factory)[0]
        self.assertTrue(replay(self.factory, run))
        self.model["nodes"]["deck"]["text"] = "drift"
        with self.assertRaisesRegex(AssertionError, "board"):
            replay(self.factory, run)

    def test_bounded(self):
        out = play(
            self.factory, policy="judge", judge=local_model(example("local")), limit=1
        )
        self.assertEqual(metrics(out)["outcomes"], {"limit": 4})

    def test_regression(self):
        sys.path.insert(0, str(ROOT / "examples"))
        try:
            namespace = {}
            exec(regression(play(self.factory)[0]), namespace)
            namespace["ReplayTest"]("test_observed_path").test_observed_path()
        finally:
            sys.path.pop(0)

    def test_contrast(self):
        self.assertEqual(accessible([dict(name="Go", fg=[255] * 3, bg=[0] * 3)]), [])
        self.assertEqual(
            len(
                accessible(
                    [
                        dict(
                            name="",
                            interactive=True,
                            clipped=True,
                            fg=[100] * 3,
                            bg=[110] * 3,
                        )
                    ]
                )
            ),
            4,
        )

    def test_frame_drift(self):
        a, b = play(self.factory)[:2]
        for t, v in [(a, 1), (b, 3)]:
            t["states"][0]["frame"] = [[0, v]]
        self.assertEqual(
            compare(a, b), [dict(turn=0, mean_absolute_error=1, changed_pixels=1)]
        )
        b["steps"][0]["action"] = "walk"
        with self.assertRaises(ValueError):
            compare(a, b)
