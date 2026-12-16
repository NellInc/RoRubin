import json
import unittest
from pathlib import Path
from rorubin.bollocks import review
from rorubin.focus import PROBES, assess, focused
from rorubin.providers import DecisionAPI
from study import focus, meaning


def decision(**kw):
    return assess(dict(dict.fromkeys(PROBES, 0), **kw))


class FocusTests(unittest.TestCase):
    def test_require_corroboration_for_wit(self):
        self.assertNotEqual(decision(wit=0.99)["status"], "review")
        self.assertNotEqual(decision(leap=1, overall=0.49)["status"], "review")
        self.assertEqual(decision(wit=0.5, leap=0.5)["reasons"], ["wit"])
        self.assertEqual(decision(logic=0.35)["status"], "uncertain")

    def test_counterevidence_only_counters_general_objection(self):
        d = dict(wordplay=0.4, leap=0.9, overall=0.85)
        self.assertEqual(decision(**d)["status"], "wordplay")
        self.assertEqual(decision(**d, logic=0.35)["status"], "review")
        self.assertIn("logic", decision(**d, logic=0.5)["reasons"])
        self.assertIn("wit", decision(**d, wit=0.5)["reasons"])

    def test_same_ending_different_setup_and_reordered_ids(self):
        seen = []

        def judge(body):
            seen.extend(body["questions"].values())
            return {
                k: (
                    "Judge this ending:" in q
                    and "shed" in q
                    and q.startswith(PROBES["logic"])
                )
                for k, q in reversed(list(body["questions"].items()))
            }

        provider = DecisionAPI("fake", judge, max_questions=2)
        text = "The key is in the shed.\n\nThat settles it."
        items = review(text, provider, focus=True)["passages"]
        self.assertEqual([r["status"] for r in items], ["no-signal", "review"])
        self.assertEqual(items[1]["reasons"], ["logic"])
        self.assertEqual(len(seen), 10)
        self.assertEqual(
            focused(text.split("\n\n"), provider, independent=True)[1]["status"],
            "no-signal",
        )

    def test_defence_is_still_available(self):
        def judge(body):
            return dict.fromkeys(body["questions"], 0.2)

        root = Path(__file__).resolve().parents[1] / "examples"
        r = review(
            (root / "bollocks.txt").read_text(),
            DecisionAPI("example", judge),
            focus=True,
            defences=json.loads((root / "defences.json").read_text()),
        )
        self.assertEqual(len(r["passages"][2]["scores"]), 5)
        self.assertEqual(r["defences"]["3"]["status"], "review")

    def test_blinding_separation_and_direction(self):
        old = {r["text"] for b in meaning.groups() for r in b}
        for batch in focus.groups():
            self.assertEqual(len({r["pair"] for r in batch}), 24)
            self.assertFalse(old.intersection(r["text"] for r in batch))

        def judge(arm, body):
            self.assertEqual(set(body), {"model", "input", "questions"})
            for q in body["questions"].values():
                self.assertNotIn('"expected":', q["instructions"])
                self.assertNotIn('"pair":', q["instructions"])
            return {k: {"noul": 0} for k in body["questions"]}

        rows = focus.evaluate(judge)
        self.assertEqual(focus.counts(rows, "focused")["fn"], 120)
        self.assertEqual(focus.counts(rows, "focused")["pairs"], 0)

    def test_fail_closed_on_incomplete_or_corrupt_answers(self):
        records = [json.loads(line) for line in focus.RECORDS.read_text().splitlines()]
        for corrupted in (records[:-1], records + [records[0]], records[::-1]):
            with self.assertRaises(ValueError):
                focus.replay(corrupted)
        records[0]["values"][0] = float("nan")
        with self.assertRaises(ValueError):
            focus.replay(records)
