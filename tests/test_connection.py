import json
import unittest
from rorubin.connection import audit_lines, CHECKS
from rorubin.providers import DecisionAPI
from study import focus, connection, meaning


class ConnectionTests(unittest.TestCase):
    def test_counterevidence_direction_and_split(self):
        item = dict(purpose="joke", setup="One setup.", line="Same line.")

        def answer(gap, fit, repair):
            def scores(body):
                return {
                    k: next(
                        s
                        for q, s in zip(CHECKS["joke"].values(), (gap, fit, repair))
                        if p.startswith(q)
                    )
                    for k, p in reversed(list(body["questions"].items()))
                }

            return audit_lines([item], DecisionAPI("tiny", scores, max_questions=2))[0]

        self.assertEqual(answer(0.7, 0.9, 0.1)["status"], "no-signal")
        self.assertEqual(answer(0.7, 0.1, 0.1)["status"], "review")
        self.assertEqual(answer(0.7, 0.1, 0.1)["objections"], ["gap", "lack_of_fit"])
        self.assertTrue(answer(0.7, 0.9, 0.6)["split"])
        self.assertFalse(answer(0.7, 0.1, 0.6)["split"])
        self.assertEqual(answer(0.5, 0.5, 0.2)["status"], "review")
        self.assertEqual(answer(0.4, 0.9, 0.45)["status"], "uncertain")

    def test_bad_input_rejected_before_scoring(self):
        bad = dict(purpose="joke", setup="A", line="B")
        for data in [
            [],
            {},
            [dict(bad, purpose="novel")],
            [dict(bad, setup=" ")],
            [dict(bad, expected=True)],
            [bad, None],
        ]:
            with self.assertRaises(ValueError):
                audit_lines(data, lambda _: self.fail("called provider"))

    def test_duplicate_items_are_scored_once(self):
        seen = []

        def scores(b):
            seen.extend(b["questions"])
            return dict.fromkeys(b["questions"], False)

        item = dict(purpose="argument", setup="A", line="B")
        out = audit_lines([item, item], DecisionAPI("yesno", scores))
        self.assertEqual(len(seen), 3)
        self.assertEqual([r["item"] for r in out], [1, 2])

    def test_setup_pairs_are_held_apart(self):
        old = {
            r["text"] for trial in (focus, meaning) for b in trial.groups() for r in b
        }
        texts = set()
        lines = {}
        for b in connection.groups():
            self.assertEqual(len(set(r["pair"] for r in b)), 20)
            for row in b:
                item = row["item"]
                self.assertEqual(
                    lines.setdefault(row["pair"], item["line"]), item["line"]
                )
                texts.add(item["setup"] + " " + item["line"])
        self.assertEqual(len(texts), 160)
        self.assertFalse(old.intersection(texts))

    def test_recorded_punchline_swap(self):
        records = [
            json.loads(line) for line in connection.RECORDS.read_text().splitlines()
        ]
        rows = focus.replay(records, connection.evaluate)
        swap = [r for r in rows if r["pair"] == "joke:28"]
        self.assertEqual(len(swap), 2)
        self.assertTrue(all(r["lines"] == r["expected"] for r in swap))
        self.assertFalse(any(r["raw"] for r in swap))
        with self.assertRaises(ValueError):
            focus.replay(records[:-1], connection.evaluate)
