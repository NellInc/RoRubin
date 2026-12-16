import unittest
from rorubin.voice import review, PROBES, WATSON
from rorubin.providers import DecisionAPI
from study.voice import load, summary, guardrails


class EssayTests(unittest.TestCase):
    def test_independent_thresholds_and_defence(self):
        x = dict(kind="prose", context="The setup.", text="The ending.")
        for p, g, status, triggers in [
            (0.49, 0.19, "no-signal", []),
            (0.5, 0.19, "uncertain", []),
            (0.75, 0.19, "review", ["padding"]),
            (0.1, 0.2, "review", ["gag"]),
            (0.8, 0.23, "review", ["padding", "gag"]),
        ]:
            values = dict(advance=0.75, padding=p, gag=g, voice=0.85)
            seen = []

            def judge(body):
                seen.extend(body["questions"].values())
                return {
                    key: next(
                        values[k]
                        for k, q in PROBES.items()
                        if instruction.startswith(q)
                    )
                    for key, instruction in reversed(body["questions"].items())
                }

            a, b = review(
                [x, dict(x, kind="joke")], DecisionAPI("test", judge, max_questions=2)
            )
            self.assertEqual(len(seen), 4)
            self.assertTrue(
                all(
                    "watson" not in prompt.lower() and '"kind"' not in prompt
                    for prompt in seen
                )
            )
            self.assertEqual(a["status"], status)
            self.assertEqual(a["triggers"], triggers)
            self.assertEqual(a["scores"], b["scores"])
            if status != "no-signal":
                self.assertEqual(a["counterevidence"], ["advance", "voice"])
                self.assertTrue(a["questions"])

    def test_invalid(self):
        for bad in [
            None,
            [],
            [{}],
            [dict(kind="joke", context="  ", text="Ending.")],
            [dict(kind="prose", context="Brief", text="Line", grade=3)],
        ]:
            with self.assertRaises(ValueError):
                review(bad, lambda _: self.fail("should not send"))

    def test_recovered_profile_and_meters(self):
        self.assertEqual(guardrails(load("voice-scores.jsonl")[:45]), WATSON)
        usage = summary()["usage"]
        for arm, n in [("raw", 15), ("watson", 60), ("challenge", 15)]:
            records = (
                load("voice-challenge.jsonl")
                if arm == "challenge"
                else [
                    r for r in load("voice-observations.jsonl") if len(r["values"]) == n
                ]
            )
            self.assertEqual(
                sum(v[arm]["tokens"] for v in usage.values()),
                sum(r["tokens"] for r in records),
            )
            self.assertEqual(usage["test"][arm]["questions"], 6 * n)
