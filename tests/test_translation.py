import unittest
from rorubin.translate import inspect
from rorubin.batch import plan, resolve
from rorubin.judge import encode


class Translation(unittest.TestCase):
    def check(self, a, b, target="fr", **kw):
        return [
            x["rule"]
            for x in inspect(
                {
                    "from": "en",
                    "to": target,
                    "segments": [dict(id="1", source=a, target=b, **kw)],
                }
            )["segments"][0]["issues"]
        ]

    def test_localisation(self):
        self.assertEqual(self.check("Price €1,250.50", "Prix : 1 250,50 €"), [])
        self.assertEqual(self.check("Train at 7:30", "قطار الساعة ٧:٣٠", "ar"), [])
        self.assertEqual(self.check("Buy {x} for {y}", "Pour {y}, acheter {x}"), [])
        self.assertIn("quantity", self.check("Weight: 1.3 kg", "Poids : 1,4 kg"))
        self.assertIn("unit", self.check("Weight: 13 kg", "Poids : 13 mg"))
        self.assertIn("placeholder", self.check("Dear {name}", "Cher {user}"))
        self.assertIn(
            "protected", self.check("Call Jo", "Appelez Joe-Joe", keep=["Jo"])
        )

    def test_conditions(self):
        self.assertIn("protected", self.check("Call Jo", "Appelez Joe", keep=["Jo"]))
        self.assertEqual(self.check("Call Jo", "Appelez Jo", keep=["Jo"]), [])
        self.assertIn(
            "boundary", self.check("Children under 6", "6歳以下のお子様", "ja")
        )
        self.assertIn(
            "boundary", self.check("Children under six", "6歳以下のお子様", "ja")
        )
        self.assertEqual(self.check("Children under 6", "6歳未満のお子様", "ja"), [])
        self.assertIn(
            "restriction",
            self.check("Only members may enter.", "Los socios pueden entrar.", "es"),
        )
        self.assertNotIn(
            "restriction",
            self.check(
                "Only members may enter.", "Solo pueden entrar los socios.", "es"
            ),
        )
        self.assertIn(
            "modality",
            self.check("You must not go.", "Vous n’êtes pas obligé de partir."),
        )

    def test_duplicate_and_context(self):
        rows = [
            dict(
                id=str(i),
                source="Leave",
                target="Sortir",
                context="room" if i < 2 else "job",
            )
            for i in range(3)
        ]
        report = inspect(
            {"from": "en", "to": "fr", "segments": rows},
            lambda p: {k: {"noul": 0.8} for k in p["questions"]},
        )
        self.assertEqual(report["batch"]["unique"], 6)
        self.assertEqual(report["review"], 3)

    def test_bytes_and_fanout(self):
        prompts = ["a", "猫" * 3, "a", "a longer question", "b"]
        packs = plan(prompts, "ctx", max_questions=2, max_bytes=240)
        self.assertTrue(all(len(encode(x["body"])) <= 240 for x in packs))
        self.assertEqual(len(packs), 2)

        def answer(p):
            return {
                k: {"noul": float(v["instructions"] == "a")}
                for k, v in p["questions"].items()
            }

        self.assertEqual(resolve(prompts, "ctx", answer), [1, 0, 1, 0, 0])
        with self.assertRaises(ValueError):
            plan(["猫" * 200], "ctx", max_bytes=240)

    def test_bulk_limits_and_reuse(self):
        prompts = [str(i) for i in range(2100)] * 5
        packs = plan(prompts, "shared")
        self.assertEqual([len(b["slots"]) for b in packs], [1000, 1000, 100])
        self.assertEqual(
            [b["body"] for b in packs],
            [b["body"] for b in plan(prompts[::-1], "shared")],
        )
        wide = plan(["猫" * 1000 + str(i) for i in range(75)], "shared")
        self.assertEqual(len(wide), 2)
        self.assertTrue(all(len(encode(x["body"])) <= 198000 for x in wide))

    def test_mixed_width_saturates_both_limits(self):
        prompts = [f"{i} " + "これはテストです。" * (i % 10 + 1) for i in range(10000)]
        packs = plan(prompts, "shared context")
        self.assertEqual(len(packs), 10)
        self.assertTrue(
            all(
                len(p["slots"]) == 1000 and len(encode(p["body"])) <= 198000
                for p in packs
            )
        )
