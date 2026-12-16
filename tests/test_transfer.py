import json
import unittest

from rorubin.judge import fingerprint
from study.transfer import compare, performance, run, signflip, validate
from study.run import read
from study.transport import execute
from study.trial import requests, schedule, material
from study.overhead import benchmark


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets = requests()
        cls.records = read("transfer-observations.json")

    def test_locked_inputs(self):
        self.assertEqual(
            fingerprint({k: fingerprint(b) for k, (b, _) in self.packets.items()}),
            "058e682e22f190f874ca6a335a32de4aeb80fd1cddc50b0a003a5465614ded2a",
        )
        self.assertEqual(len(schedule()), 83)
        self.assertEqual(len(material()), 140)
        self.assertEqual(
            len({r["group"] for r in material() if r["label"] is not None}), 66
        )
        self.assertEqual(len(self.records), 99)

    def test_offline_reconstruction(self):
        self.assertEqual(run(self.records), read("transfer-results.json"))
        self.assertEqual(benchmark(self.records, rounds=2)["pairs"], 16)

    def test_reject_mismatch_and_omissions(self):
        r = self.records[0]
        for patch in (
            {"sha256": "0" * 64},
            {"values": r["values"][:-1]},
            {"values": [float("nan")] + r["values"][1:]},
            {"wall": 0},
            {"repeat": False},
            {"note": "extra"},
        ):
            with self.assertRaises(ValueError):
                validate({**r, **patch}, self.packets)
        for bad in (self.records[:-1], self.records[::-1], self.records + [r]):
            with self.assertRaises(ValueError):
                run(bad)

    def test_flip_and_cluster_calculation(self):
        self.assertEqual(signflip([0, 0]), 1)
        self.assertEqual(signflip([1, -1]), 1)
        self.assertEqual(signflip([2, 1, 1, 0]), 0.25)
        d = compare({"A": 0.5, "B": 0.6}, {"A": 0.499, "B": 0.7})
        self.assertEqual((d["changed"], d["flips"]), (2, 1))
        with self.assertRaises(ValueError):
            compare({"A": 0.1}, {"B": 0.1})

    def test_cached_cost(self):
        p = performance(
            [
                dict(
                    wall=1,
                    sender=0.5,
                    values=[1],
                    usage=dict(
                        promptTokenCount=1000,
                        cachedContentTokenCount=200,
                        totalTokenCount=1100,
                    ),
                )
            ]
        )
        self.assertAlmostEqual(p["usd"], 0.000355)

    def test_keyed_generation_rejects_ambiguous_answers(self):
        req = requests(True)
        for payload in (
            '{"q0":"Y","q0":"N","q1":"N"}',
            '{"q1":"N"}',
            '{"q0":"?","q1":"N"}',
        ):

            def send(arm, b):
                return {
                    "candidates": [
                        {
                            "finishReason": "STOP",
                            "content": {"parts": [{"text": payload}]},
                        }
                    ],
                    "usageMetadata": {},
                }

            with self.assertRaises(ValueError):
                execute("flash.economics", 0, req, send, True)

    def test_roundtrip_never_assumes_key_iteration_order(self):
        req = requests(True)

        def send(arm, b):
            self.assertEqual(set(json.loads(b)["questions"]), {"q0", "q1"})
            return {"answers": {"q1": {"noul": 0.7}, "q0": {"noul": 0.2}}, "usage": {}}

        for a in ("rr", "wire", "direct"):
            self.assertEqual(
                execute(a + ".economics", 0, req, send, True)["values"], [0.2, 0.7]
            )
