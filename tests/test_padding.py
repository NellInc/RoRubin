import unittest

from rorubin.voice import CHECKS, DIRECT, PROBES, review_essay
from rorubin.providers import DecisionAPI
from study.padding import decisions, load


class FillerTests(unittest.TestCase):
    def run_line(self, raw=0.25, crosscheck=True, **changes):
        scores = dict(
            advance=0.34,
            voice=0.49,
            padding=0.30,
            gag=0.19,
            stock=0.8,
            anchor=0.15,
            hollow=0.5,
        )
        scores.update(changes)
        sent = []

        def judge(body):
            results = {}
            for key, q in body["questions"].items():
                sent.append(q)
                results[key] = (
                    raw
                    if q.startswith(DIRECT)
                    else next(
                        scores[k]
                        for k, p in {**PROBES, **CHECKS}.items()
                        if q.startswith(p)
                    )
                )
            return results

        x = dict(kind="prose", context="Last bus: 6.10.", text="Transport is changing.")
        a, b = review_essay(
            [x, dict(x, kind="joke")],
            DecisionAPI("test", judge, max_questions=2),
            crosscheck=crosscheck,
        )
        self.assertEqual(a["status"], b["status"])
        self.assertEqual(a["evidence"], x)
        self.assertEqual(
            len(sent),
            4
            + int(crosscheck)
            + (3 if scores["voice"] < 0.5 and scores["padding"] >= 0.3 else 0),
        )
        return a

    def test_second_read_protects_contribution_and_voice(self):
        self.assertEqual(self.run_line()["triggers"], ["padding"])
        for change in [
            dict(advance=0.35),
            dict(anchor=0.35),
            dict(voice=0.50),
            dict(padding=0.29),
            dict(stock=0.79),
        ]:
            r = self.run_line(**change)
            self.assertEqual(r["status"], "disagree")
            self.assertFalse(r["triggers"])
            self.assertTrue(r["direct"]["flag"])
        self.assertEqual(self.run_line(advance=0.35, anchor=0.149)["status"], "review")
        self.assertEqual(self.run_line(hollow=0.90, stock=0.79)["status"], "review")
        self.assertEqual(self.run_line(voice=0.75, gag=0.2)["triggers"], ["gag"])

    def test_direct_objection_does_not_overwrite_verdict(self):
        self.assertEqual(self.run_line(raw=0.249, voice=0.75)["status"], "no-signal")
        self.assertEqual(
            self.run_line(raw=0.249, padding=0.6, voice=0.75)["status"], "uncertain"
        )
        self.assertNotIn("direct", self.run_line(crosscheck=False))
        self.assertEqual(self.run_line(raw=0.01)["status"], "review")
        self.assertEqual(self.run_line(advance=0.36)["counterevidence"], ["advance"])

    def test_no_raw_objection_silently_dropped(self):
        for name in ["larger", "confirm"]:
            for row in load("padding-" + name + ".jsonl"):
                flags = decisions(row)
                if flags["raw"]:
                    self.assertIn(row["status"], ["review", "disagree"])
                if row["status"] == "disagree":
                    self.assertFalse(flags["watson"])
