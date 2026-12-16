import unittest
from rorubin.providers import DecisionAPI
from rorubin.taste import PROBES, assess
from study.taste import best, vote


class TasteTests(unittest.TestCase):
    def test_boundary_and_dissent(self):
        joke = dict(kind="joke", context="Setup", text="Ending")
        prose = dict(joke, kind="prose")
        scores = {
            "smile": 0.3,
            "surprise": 0.7,
            "forced": 0.96,
            "standalone": 0.4,
            "point": 0.5,
            "patchwork": 0.7,
        }
        log = []

        def answer(body):
            log.extend(body["questions"])
            return {
                key: next(
                    scores[k]
                    for group in PROBES.values()
                    for k, q in group.items()
                    if p.startswith(q)
                )
                for key, p in reversed(list(body["questions"].items()))
            }

        a, b, c = assess(
            [joke, prose, joke], DecisionAPI("test", answer, max_questions=2)
        )
        self.assertEqual(len(log), 6)
        self.assertEqual(a["fit"], 0.5)
        self.assertTrue(a["split"])
        self.assertIn("forced", a["questions"])
        self.assertEqual(a["status"], "no-signal")
        self.assertEqual(c["scores"], a["scores"])
        self.assertEqual(c["item"], 3)
        self.assertEqual(b["status"], "review")
        self.assertAlmostEqual(b["fit"], 0.4)
        self.assertIn("patchwork", b["questions"])
        for report in (a, b):
            self.assertEqual(
                report["status"] == "review",
                vote(
                    dict(taste=report["scores"], kind=report["evidence"]["kind"]),
                    "taste",
                ),
            )

    def test_broken_input_never_sent(self):
        valid = dict(kind="joke", context="Setup", text="Ending")
        for items in [
            [],
            None,
            [None],
            [dict(valid, context=" ")],
            [dict(valid, kind="story")],
            [valid, dict(valid, rating=1)],
        ]:
            with self.assertRaises(ValueError):
                assess(items, lambda _: self.fail("sent"))

    def test_bar_changes_decision_without_changing_request(self):
        cases = [dict(kind="joke", context="Setup", text="Ending")]
        seen = []

        def judge(b):
            seen.append(b)
            return {k: {"noul": 0.75} for k in b["questions"]}

        normal = assess(cases, judge)[0]
        picky = assess(cases, judge, bar=0.8)[0]
        self.assertEqual(seen[0], seen[1])
        self.assertFalse(normal["forced_review"])
        self.assertTrue(picky["forced_review"])
        for bar in [-1, 0, True, float("nan"), 1.5]:
            with self.assertRaises(ValueError):
                assess(cases, lambda _: self.fail("sent"), bar=bar)

    def test_tuning_tie_prefers_center(self):
        rows = [dict(kind="joke", grade=g, raw=v) for g, v in [(0, 0.11), (2, 0.91)]]
        self.assertEqual(best(rows, lambda r: r["raw"]), 0.5)

    def test_desk_abstentions(self):
        from study.taste import agreement

        rows = [dict(kind="joke", raw=0.19, taste=dict(smile=0.8, surprise=0.7))] * 12
        self.assertEqual(
            agreement(rows, "K" + "U" * 11),
            dict(definite=1, unclear=11, raw=0, calibrated=1, taste=1),
        )
        for s in ("K" * 11, "C" * 13, "X" * 12):
            with self.assertRaises(ValueError):
                agreement(rows, s)
