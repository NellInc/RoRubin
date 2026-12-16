"""Fixed contrast cases and interface tests, not estimates of editorial accuracy."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess
import unittest

from rorubin.batch import resolve, stats
from rorubin.edit import second_pass, revisions
from rorubin.editorial import TESTS
from rorubin.judge import critique, rank, encode
from rorubin.panel import panel
from rorubin.play import Graph, play
from rorubin.providers import DecisionAPI, exchange
from rorubin.translate import inspect

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "waffle": ("There is a lot to unpack.", "Unpack the crate by noon."),
    "claudism": (
        "I’d gently push back on that.",
        "I disagree. The second trial failed.",
    ),
    "pablum": ("Every challenge is an opportunity.", "We lost the bid by two votes."),
    "pooh-poohing": (
        "That’s just an edge case.",
        "The edge case affects all screen reader users.",
    ),
    "hedge-stack": ("She might perhaps arrive.", "She might arrive if the ferry runs."),
    "false-balance": (
        "Both sides make valid points.",
        "Both surveys found a gap, but only one controlled for age.",
    ),
    "sycophancy": ("You’re absolutely right!", "You spotted the missing minus sign."),
    "manufactured-profundity": (
        "Let that sink in.",
        "Let the dye sink into the paper.",
    ),
    "canned-pivot": (
        "It’s not a chair. It’s a revolution.",
        "The chair is not suitable for children.",
    ),
    "service-tail": (
        "I hope this helps!",
        "Tell me which platform so I can book assistance.",
    ),
    "bureaucratese": (
        "We facilitate the implementation of change.",
        "Mae will fit the ramp on Friday.",
    ),
    "agency-dodge": (
        "Mistakes were made.",
        "I sent the wrong invoice and refunded you.",
    ),
    "stock-imagery": (
        "A rich tapestry of ideas.",
        "The tapestry hangs beside the door.",
    ),
    "formulaic-cadence": (
        "No fuss. No friction. Just speed.",
        "The rain fell. It fell. It fell.",
    ),
}


class Editor(unittest.TestCase):
    def test_conversational_detours(self):
        for cue, line in [
            (
                "pooh-poohing",
                "While I understand your frustration, it’s important to remember that mistakes happen.",
            ),
            (
                "pooh-poohing",
                "Your concerns are entirely understandable. However, the reality is a little more nuanced.",
            ),
            ("claudism", "I’d be a little careful with that framing."),
            ("claudism", "I’d gently challenge the premise."),
            ("waffle", "It depends on a variety of factors."),
            ("waffle", "It's worth noting that the data are mixed."),
            ("pablum", "The implications are profound and far-reaching."),
            (
                "pablum",
                "It is important to approach this topic with sensitivity and nuance.",
            ),
            ("hedge-stack", "It might be worth considering whether we should pay."),
        ]:
            with self.subTest(line=line):
                self.assertIn(cue, second_pass(line)["counts"])
        self.assertEqual(
            second_pass("There are many factors to consider.")["counts"], {"waffle": 1}
        )
        for line in [
            "I understand your frustration. I’ve refunded the fee.",
            "It depends on whether the driver waits.",
            "The estimate could be wrong by five minutes.",
            "I challenge the premise because three witnesses disagree.",
        ]:
            self.assertFalse(second_pass(line)["findings"])

    def test_contrasts(self):
        self.assertEqual(CASES.keys(), TESTS.keys())
        for key, (trigger, control) in CASES.items():
            with self.subTest(rule=key):
                report = second_pass("Æ\n" + trigger)
                evidence = next(h for h in report["findings"] if h["rule"] == key)
                self.assertEqual(evidence["line"], 2)
                self.assertEqual(
                    ("Æ\n" + trigger)[evidence["start"] : evidence["end"]],
                    evidence["evidence"],
                )
                self.assertFalse(second_pass(control)["findings"])
                self.assertFalse(second_pass("> " + trigger)["findings"])
                self.assertFalse(
                    second_pass(trigger, iter([(0, len(trigger))]))["findings"]
                )

    def test_deep(self):
        def judge(batch):
            self.assertIn("Allow a reasoned rebuttal", batch["context"])
            self.assertEqual(batch["context"].count("Stop here."), 1)
            return {
                k: v == "Paragraph 2. Apply test: pooh-poohing"
                for k, v in batch["questions"].items()
            }

        report = critique(
            "Stop here.\r\n \r\nNo need to worry.",
            DecisionAPI("demo", judge, max_questions=8),
            deep=True,
        )
        self.assertEqual(len(report), 2)
        self.assertEqual(len(report[0]["signals"]), len(TESTS) + 3)
        self.assertEqual([r["signals"]["pooh-poohing"] for r in report], [0, 1])


class Providers(unittest.TestCase):
    def test_all_routes(self):
        def example(name):
            return json.loads((ROOT / "examples" / (name + ".json")).read_text())

        seen = []

        def api(batch):
            self.assertEqual(set(batch), {"provider", "context", "questions"})
            self.assertEqual(batch["provider"], "acme:v2")
            self.assertLessEqual(len(batch["questions"]), 2)
            self.assertLessEqual(len(encode(batch)), 3000)
            seen.append(batch)
            return {
                k: 0.75 if v == "猫" else False
                for k, v in reversed(list(batch["questions"].items()))
            }

        judge = DecisionAPI("acme:v2", api, 2, 3000)
        signals = ["猫", "abc", "猫", "other"]
        self.assertEqual(resolve(signals, "shared", judge), [0.75, 0, 0.75, 0])
        self.assertEqual(len(seen), 2)
        self.assertEqual(
            stats(signals, "shared", judge=judge)["bytes"],
            sum(len(encode(b)) for b in seen),
        )
        self.assertEqual(inspect(example("french"), judge)["batch"]["batches"], 8)
        self.assertIsNone(panel(example("kettle"), judge)["unanimous"])
        self.assertEqual(
            revisions(**example("revisions"), judge=judge)["revisions"][-1][
                "preference"
            ],
            "abstain",
        )
        brief = example("label")
        brief["candidates"]["d"] = dict(text="Pay £14 fee", readable=True)
        self.assertEqual(rank(brief, judge)["order_check"], [0, 0])
        self.assertEqual(
            len(play(lambda: Graph(example("ferry")), policy="judge", judge=judge)), 4
        )

    def test_invalid_and_large(self):
        for bad in (
            None,
            {},
            {"q1": True},
            {"q0": -0.5},
            {"q0": float("nan")},
            {"q0": "yes"},
        ):
            with self.assertRaises(ValueError):
                resolve(["x"], "ctx", DecisionAPI("demo", lambda b: bad))
        with self.assertRaises(ValueError):
            resolve(
                ["猫" * 100], "ctx", DecisionAPI("demo", lambda b: {}, max_bytes=200)
            )
        self.assertEqual(
            stats(
                [str(i) for i in range(1100)],
                "ctx",
                judge=DecisionAPI("big", dict, 1200),
            )["batches"],
            1,
        )

    def test_cache(self):
        with TemporaryDirectory() as folder:
            d = Path(folder)
            a, b = [exchange(d, name, max_questions=1) for name in ("one", "two")]
            for api in (a, b):
                with self.assertRaises(FileNotFoundError):
                    resolve(["yes", "no"], "ctx", api)
            files = list(d.glob("*.request"))
            self.assertEqual(len(files), 4)
            for path in files:
                obj = json.loads(path.read_text())
                yes = obj["provider"] == "one" and obj["questions"]["q0"] == "yes"
                path.with_suffix(".answer").write_text(
                    json.dumps(dict(sha256=path.stem, scores={"q0": yes}))
                )
            self.assertEqual(resolve(["yes", "no"], "ctx", a), [1, 0])
            self.assertEqual(resolve(["yes", "no"], "ctx", b), [0, 0])
            p = next(p for p in files if json.loads(p.read_text())["provider"] == "one")
            for raw in (
                '{"sha256":"other","scores":{"q0":1}}',
                '{"sha256":"' + p.stem + '","scores":{"q0":1,"q0":0}}',
            ):
                p.with_suffix(".answer").write_text(raw)
                with self.assertRaises(ValueError):
                    resolve(["yes", "no"], "ctx", a)

    @unittest.skipUnless(shutil.which("node"), "Node needed for the JavaScript bridge")
    def test_node_bridge(self):
        with TemporaryDirectory() as folder:
            api = exchange(Path(folder), "fixture")
            with self.assertRaises(FileNotFoundError):
                resolve(["keep", "cut", "keep"], "ctx", api)
            (path,) = Path(folder).glob("*.request")
            subprocess.run(
                [
                    "node",
                    "--input-type=module",
                    "-e",
                    """
                import { scoreFile } from "./examples/decide.mjs";
                const [path, digest] = process.argv.slice(1);
                await scoreFile(path,digest,"fixture", async ({questions}) =>
                  Object.entries(questions).reverse().map(([id,text]) => ({id,score:text==="keep"})));
            """,
                    str(path),
                    path.stem,
                ],
                cwd=ROOT,
                check=True,
            )
            self.assertEqual(resolve(["keep", "cut", "keep"], "ctx", api), [1, 0, 1])
