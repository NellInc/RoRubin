import unittest

from rorubin.connection import audit_lines
from rorubin.providers import DecisionAPI
from study.field import decision, selection, batches, load


class FieldChecks(unittest.TestCase):
    def test_grades_and_boundaries(self):
        for purpose, threshold in (("argument", 0.2), ("joke", 0.5)):
            item = dict(purpose=purpose, setup="Source", line="Claim")
            for fit in (0.19, 0.2, 0.49, 0.5, 0.99):

                def judge(b):
                    return {k: fit for k in b["questions"]}

                report = audit_lines([item], DecisionAPI("test", judge), grounded=True)[
                    0
                ]
                expected = (
                    "review"
                    if fit < threshold
                    else "uncertain"
                    if fit < 0.5
                    else "no-signal"
                )
                self.assertEqual(report["status"], expected)
                self.assertEqual(report["threshold"], threshold)
                self.assertEqual(report["fit"], fit)
                self.assertEqual(report["evidence"], item)
                self.assertEqual(
                    decision(
                        {"pair": "j0" if purpose == "joke" else "c0", "grounded": fit},
                        "grounded",
                    ),
                    expected == "review",
                )

    def test_batch_and_role(self):
        a = dict(purpose="argument", setup="Source", line="Claim")
        b = dict(a, purpose="joke")
        seen = []

        def judge(body):
            seen.extend(body["questions"].values())
            return {
                k: 0.7 if "word" in q else 0.1 for k, q in body["questions"].items()
            }

        results = audit_lines(
            [a, b, a], DecisionAPI("test", judge, max_questions=1), grounded=True
        )
        self.assertEqual(len(seen), 2)
        self.assertEqual(
            [r["status"] for r in results], ["review", "no-signal", "review"]
        )
        with self.assertRaises(ValueError):
            audit_lines([dict(a, votes=4)], judge, grounded=True)

    def test_blind_selection_ignores_labels(self):
        rows = load("field-scores.jsonl")
        selected = selection(rows)
        self.assertEqual(len(set(x["pair"] for x in selected)), 8)
        self.assertEqual(
            [r["key"] for r in selected],
            [
                r["key"]
                for r in selection([dict(x, tag="hidden") for x in reversed(rows)])
            ],
        )

    def test_separate_siblings(self):
        data = [
            dict(pair=f"c{i}", item=dict(purpose="argument", i=i)) for i in range(320)
        ]
        data.extend(
            dict(pair=f"j{i // 4}", item=dict(purpose="joke", i=i)) for i in range(160)
        )
        groups = list(batches(data))
        self.assertEqual(len(groups), 16)
        for group in groups:
            self.assertEqual(len({r["pair"] for r in group}), 30)

    def test_unclear_has_no_vote(self):
        from study.field import agreement

        rows = load("field-scores.jsonl")
        result = agreement(rows, "U" * 8)
        self.assertEqual(result.pop("unclear"), 8)
        self.assertFalse(any(result.values()))
        for bad in ("Y" * 7, "Y" * 9, "NNNNXNNN"):
            with self.assertRaises(ValueError):
                agreement(rows, bad)

    def test_direct_fit_uses_raw_positive_prompts_and_threshold(self):
        from study.field import POSITIVE
        from rorubin.judge import encode

        items = [dict(purpose=kind, setup="Source", line="Claim") for kind in POSITIVE]
        answers = {
            POSITIVE[x["purpose"]] + " " + encode(x).decode(): v
            for x, v in zip(items, (0.49, 0.50))
        }

        def judge(body):
            return {k: answers[q] for k, q in body["questions"].items()}

        results = audit_lines(items, DecisionAPI("direct", judge), direct_fit=True)
        self.assertEqual([r["status"] for r in results], ["review", "no-signal"])
        with self.assertRaises(ValueError):
            audit_lines(items, judge, grounded=True, direct_fit=True)
