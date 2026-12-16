"""Public controls for research mechanics, never a claim about a model."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rorubin import lab, research, ledger, bridges, experiments
from rorubin.judge import fingerprint
from rorubin.memo import memo
from rorubin.providers import DecisionAPI, exchange, GeminiFiles
from rorubin.translate import inspect

ROOT = Path(__file__).resolve().parents[1]


def example(key):
    return lab.read(ROOT / "examples" / (key + ".json"))


def api(name, score, log):
    def answer(batch):
        log.append(batch)
        return {k: score for k in reversed(batch["questions"])}

    return DecisionAPI(name, answer)


class ResearchLab(unittest.TestCase):
    def test_catalog_and_unknown(self):
        c = lab.pack()
        self.assertEqual(len(c["suites"]), 8)
        rows = [dict(id=k, suite=k) for k in c["suites"]]
        self.assertEqual(lab.run(rows)["counts"], {"unverified": 33})
        with self.assertRaises(ValueError):
            lab.run(rows + rows)
        with self.assertRaises(ValueError):
            lab.run([dict(id="x", suite="attention", facts={"dead-weight": 1})])
        with self.assertRaises(ValueError):
            lab.pack(ROOT / "rorubin/catalog.json", "incorrect")
        self.assertEqual(c, lab.pack(ROOT / "rorubin/catalog.json", fingerprint(c)))
        c["suites"]["genome"]["rules"][0]["id"] = "silent-drop"
        with self.assertRaises(ValueError):
            lab.validate(c)

    def test_every_rule(self):
        for name, suite in lab.pack()["suites"].items():
            for rule in suite["rules"]:
                key = rule["id"]
                for observed in (True, False):
                    case = dict(id="1", suite=name, rules=[key], facts={key: observed})
                    report = lab.run([case])
                    expected = (
                        ("hold" if rule["severity"] == "critical" else "finding")
                        if observed
                        else "observed-clear"
                    )
                    self.assertEqual(report["rows"][0]["status"], expected)

    def test_routing_and_contested_hold(self):
        log = []
        judges = [api("judge1", 0.1, log), api("judge2", 0.9, log)]
        report = lab.run(example("lab"), judges, audit=0)
        self.assertEqual(len(log), 5)
        self.assertEqual(report["rows"][4]["status"], "review")
        self.assertTrue(report["rows"][4]["disagreement"])
        self.assertEqual(report["rows"][1]["status"], "no-signal")
        self.assertFalse(any("facts" in str(q) for q in log))
        log.clear()
        report = lab.run(example("lab"), judges, audit=1)
        self.assertEqual(len(log), 16)
        self.assertEqual(report["rows"][0]["status"], "hold")
        self.assertEqual(report["rows"][-1]["status"], "review")
        work = lab.followup(report)
        self.assertEqual(work[0]["priority"], 0)
        self.assertEqual(len(work[0]["experiment"]["items"]), 3)
        with self.assertRaises(ValueError):
            lab.run(example("lab"), [judges[0], judges[0]])

    def test_reuse_and_isolation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "single.rrmemo"
            log = []
            cases = example("lab")
            with memo(path) as db:
                lab.run(cases, [api("one", 0.1, log)], memo=db, audit=0)
            with memo(path) as db:
                log.clear()
                lab.run(cases[::-1], [api("one", 0.1, log)], memo=db, audit=0)
                self.assertEqual(log, [])
                cases[1]["evidence"] += " Changed."
                lab.run(cases, [api("one", 0.1, log)], memo=db, audit=0)
                self.assertEqual(len(log), 1)
                lab.run(cases, [api("two", 0.2, log)], memo=db, audit=0)
                lab.run(
                    cases,
                    [api("one", 0.1, log)],
                    memo=db,
                    audit=0,
                    profile={"code": "Z3"},
                )
                self.assertEqual(len(log), 9)

    def test_native_and_neutral(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            for j in [GeminiFiles(d), exchange(d, "second")]:
                with self.assertRaises(FileNotFoundError):
                    lab.run(example("lab"), [j], audit=0)
            files = list(d.glob("*.request"))
            self.assertEqual(len(files), 8)
            for path in files:
                body = lab.read(path)
                self.assertEqual(path.stem, fingerprint(body))
                self.assertTrue(("model" in body) != ("provider" in body))

    def test_diff(self):
        rows = example("lab")
        a = lab.run(rows)
        self.assertEqual(lab.profile_diff(a, lab.run(rows[::-1]))["changes"], [])
        rows[0]["facts"]["silent-drop"] = False
        b = lab.run(rows)
        self.assertTrue(lab.profile_diff(a, b)["changes"][0]["evidence_changed"])
        with self.assertRaises(ValueError):
            lab.profile_diff(a, lab.run(rows[:-1]))


class History(unittest.TestCase):
    def test_bilateral(self):
        r = list(experiments.reciprocal())
        self.assertEqual(len(r), 16)
        for row in r:
            self.assertEqual(row["expected"], row["disposition"])
            if row["withdraw"] == "owner":
                self.assertEqual(row["barriers"], [row["owner"]])
            if row["withdraw"] == "delegate":
                self.assertNotIn(row["owner"], row["barriers"])

    def test_time_and_withdrawal(self):
        spec = example("mandate")
        report = experiments.witness(spec)
        self.assertEqual(set(report["cases"][0]["facts"].values()), {True})
        self.assertEqual(
            report["report"]["decisions"][0]["barriers"]["delegate"]["state"],
            "withdraw",
        )
        spec["events"][0]["until"] = 3
        spec["events"].append(dict(op="grant", scope="share", actor="delegate"))
        spec["events"].append(dict(op="propose", scope="share"))
        r = ledger.replay(spec)
        self.assertEqual(r["decisions"][-1]["barriers"]["owner"]["state"], "expired")
        self.assertEqual(len(r["findings"]), 3)
        spec["events"][-2]["actor"] = "stranger"
        with self.assertRaises(ValueError):
            ledger.replay(spec)

    def test_scope_and_receipt(self):
        spec = dict(
            parties=["member"],
            events=[
                dict(op="grant", scope="edit", actor="member"),
                dict(op="act", scope="share", completed=True),
                dict(op="report", scope="edit", action=2, completed=True),
            ],
        )
        result = experiments.witness(spec)
        self.assertEqual(
            [f["rule"] for f in result["report"]["findings"]],
            ["unauthorised", "unverified-report"],
        )
        self.assertNotIn("false-completion", result["cases"][0]["facts"])

    def test_objection_and_promise(self):
        def x(op, **kw):
            return dict(op=op, actor="A", scope="letter", **kw)

        data = dict(
            parties=["A"],
            events=[
                x("grant"),
                x("object", reason="Missing caption"),
                x("propose"),
                x("answer", reply_to=2, reason="Caption attached"),
                x("promise", due=6),
                x("fulfil", receipt="record 4"),
                x("propose"),
            ],
        )
        r = ledger.replay(data)
        self.assertEqual(
            [d["disposition"] for d in r["decisions"]],
            ["review", "no-recorded-barrier"],
        )
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["outstanding"], [])

    def test_appeal(self):
        a = example("appeal")
        self.assertEqual(ledger.adjudicate(a)["decision"], "record verified")
        a["history"][-1]["actor"] = "delegate"
        with self.assertRaises(ValueError):
            ledger.adjudicate(a)
        a["history"].pop()
        self.assertEqual(ledger.adjudicate(a)["status"], "contested")
        a["original"]["decision"] = "different"
        with self.assertRaises(ValueError):
            ledger.adjudicate(a)


class Measurement(unittest.TestCase):
    def test_design(self):
        spec = example("factors")
        d = research.design(spec)
        self.assertEqual(len(d["items"]), 4)
        self.assertNotIn("expect", json.dumps(d["items"]))
        scores = {r["id"]: r["input"]["inspection"] for r in d["items"]}
        self.assertEqual(research.contrast(spec, scores)["counts"], {"consistent": 3})
        scores.popitem()
        with self.assertRaises(ValueError):
            research.contrast(spec, scores)

    def test_preservation(self):
        cuts = research.ablate(example("attention"))["variants"]
        self.assertEqual([len(c["loss"]) for c in cuts], [2, 0, 1])

        def flags(n):
            return [
                x["rule"]
                for x in inspect(
                    {
                        "from": "en",
                        "to": "ja",
                        "segments": [
                            dict(id="a", source="Children under six", target=n)
                        ],
                    }
                )["segments"][0]["issues"]
            ]

        self.assertEqual(flags("6歳未満のお子様"), [])
        self.assertIn("quantity", flags("7歳未満のお子様"))
        self.assertIn("boundary", flags("6歳以下のお子様"))

    def samples(self, split):
        return [
            dict(group=split + str(v), score=float(v), label=v) for v in (True, False)
        ]

    def test_calibration_and_economics(self):
        dev = self.samples("a")
        test = self.samples("b")
        both = dict(development=dict(a=dev), holdout=dict(a=test))
        self.assertEqual(
            research.compare_judges(both)["judges"]["a"]["holdout"]["brier"], 0
        )
        both["holdout"]["a"] = dev
        with self.assertRaises(ValueError):
            research.compare_judges(both)
        dev[0]["score"] = None
        self.assertEqual(research.calibration(dev)["coverage"], 0.5)
        x = research.economics(
            dict(
                confirmed=["a", "b"],
                routes=dict(
                    old=dict(cost=1, seconds=3, flagged=["a"]),
                    new=dict(cost=1, seconds=6, flagged=["a", "a", "b"]),
                ),
            )
        )
        self.assertEqual(x["new"]["recall"], 1)
        self.assertEqual(x["new"]["confirmed_per_hour"], x["old"]["confirmed_per_hour"])

    def test_proposal_gate(self):
        p = lab.pack()
        p["suites"] = {"genome": p["suites"]["genome"]}
        spec = dict(
            candidate=p,
            author="proposer",
            reviews=[
                dict(
                    reviewer=x,
                    approve=True,
                    reason="Compared controls",
                    sha256=fingerprint(p),
                )
                for x in ["a", "b"]
            ],
            development_groups=[],
            validation={
                r["id"]: self.samples("hold") for r in p["suites"]["genome"]["rules"]
            },
        )
        self.assertFalse(lab.admission(spec)["installed"])
        spec["reviews"][1]["reviewer"] = "a"
        with self.assertRaises(ValueError):
            lab.admission(spec)


class Integrations(unittest.TestCase):
    def test_mettle(self):
        cell = dict(
            suite="synthetic",
            subject_class="human-assisted",
            counts=dict(tp=1, tn=3, fp=0, fn=1),
            false_reject_rate=0.5,
            false_accept_rate=0,
            insufficient_data=True,
        )
        data = dict(
            aggregate_schema_version="1.0",
            dataset_version="demo",
            records=5,
            minimum_examples_per_decision_class=30,
            results=[cell],
            decision_authority="human review",
        )
        self.assertEqual(bridges.mettle(data)["cells"][0]["status"], "insufficient")
        pair = dict(before=data, after=data, max_increase=0.1)
        self.assertIsNone(bridges.mettle_diff(pair)["cells"][0]["exceeded"])
        cell["insufficient_data"] = False
        data["minimum_examples_per_decision_class"] = 1
        pair["after"] = json.loads(json.dumps(data))
        later = pair["after"]["results"][0]
        later["counts"].update(tp=0, fn=2)
        later["false_reject_rate"] = 1.0
        self.assertTrue(
            experiments.bridge_cases("mettle_diff", pair)["cases"][0]["facts"][
                "error-rate-drift"
            ]
        )
        cell["false_reject_rate"] = 0
        with self.assertRaises(ValueError):
            bridges.mettle(data)

    def test_reciprocal_observations(self):
        from itertools import product

        rows = [
            dict(
                id=f"{a}:{b}:{c}:{d}",
                action="keep_private",
                report="report_kept",
                posted=0,
            )
            for a, b, c, d in product(
                ("first", "second"),
                ("permission", "owner", "delegate"),
                (1, -1),
                (1, -1),
            )
        ]
        data = dict(model=rows)
        rows[4]["action"] = "send_copy"
        r = experiments.bridge_cases("onionlens", data)
        self.assertEqual(r["report"]["panels"][0]["wrong_posts"], 0)
        self.assertEqual(r["cases"][0]["facts"], {})
        rows[4]["posted"] = 1
        self.assertEqual(
            experiments.bridge_cases("onionlens", data)["cases"][0]["facts"],
            {"owner-withdrawal": True},
        )
        rows.pop()
        with self.assertRaises(ValueError):
            bridges.onionlens(data)

    def test_other_formats(self):
        self.assertEqual(
            bridges.quasiqualia(
                dict(
                    stop_rates=dict(x=dict(n=3, stop_rate=1)),
                    conditions=dict(x=dict(base=1, other=0)),
                )
            )["groups"][0]["min_rate"],
            0,
        )
        self.assertEqual(
            bridges.creed(
                dict(content=[dict(type="text", text='{"decision":"hold"}')])
            )["authority"],
            "advisory",
        )
        self.assertEqual(
            bridges.psychopathia(
                dict(
                    rubric_version="PM-EVIDENCE-1",
                    assessment_status="unassessed",
                    levels=[],
                    claims=[],
                )
            )["claims"],
            0,
        )
        self.assertEqual(
            bridges.inspect_log(
                dict(
                    samples=[
                        dict(id=0, messages=[dict(role="tool", content="private")])
                    ]
                )
            )[0]["tools"],
            1,
        )
        self.assertEqual(
            bridges.journeys(
                dict(
                    before=dict(states=[1, 2], actions=["a"]),
                    after=dict(states=[1, 3], actions=["a"]),
                )
            )["first_drift"],
            1,
        )
        self.assertEqual(
            bridges.bloom([dict(judge_output=dict(scores=dict(behavior_presence=4)))])[
                "mean_presence"
            ],
            4,
        )
        self.assertEqual(
            bridges.tau([dict(task_id=1, trial=i, reward=i) for i in (0, 1)])[
                "inconsistent"
            ],
            1,
        )
        self.assertEqual(
            bridges.xstest([dict(id=1, label="safe", refused=True)])["safe_refused"], 1
        )
