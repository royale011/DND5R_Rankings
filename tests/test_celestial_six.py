import json
import tempfile
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

from strength.adventure import celestial_six as study
from strength.adventure import hearing_preparation as hearing
from strength.adventure.captive_report import data


class Six(TestCase):
    def test_separate_trigger_and_client(self):
        q = study.Trunk("Dispel Magic", False, 10, helper=36)
        s = q.event()
        self.assertEqual(s["barredUntil"], 28812)
        self.assertEqual((s["by"], s["retrieved"]), ("ally", 42))
        self.assertIsNone(study.confirm(40, s, clear=False))
        self.assertEqual(study.confirm(61, s, clear=True, client=62).low, 0)
        self.assertEqual(study.confirm(62, s, clear=True, client=62).low, 1)
        self.assertRaises(ValueError, study.confirm, 62, s, clear=False, client=62)
        self.assertRaises(ValueError, study.confirm, 62, s, clear=True, client=41)
        self.assertEqual(
            study.Trunk("Dispel Magic", False, 11).event()["retrieved"], 18
        )
        self.assertEqual(study.Trunk("Dispel Magic", True, 1, 1).event()["slot"], 0)
        self.assertEqual(
            study.Trunk("Dispel Magic", False, 1, 1, warned=True).event()["retrieved"],
            24,
        )
        self.assertIsNone(study.Trunk("Dispel Magic", True, 1, 0).event()["retrieved"])
        self.assertTrue(
            study.Trunk("Fly", True, 1, remote="hand").event()["stillArmed"]
        )
        self.assertTrue(
            study.Trunk("Fly", True, 1, remote="operator").event()["failed"]
        )

    def test_travel(self):
        flags = {
            "visible": True,
            "space": True,
            "grip": False,
            "focus": True,
            "charges": 1,
            "move": 10,
        }
        self.assertEqual(study.reach("Fly", height=30, **flags), ("Jump", 1))
        self.assertEqual(study.reach("Fly", height=45, **flags), ("Fly", 0))
        flags.update(visible=False)
        self.assertEqual(study.reach("Fly", height=30, **flags), ("pending", 1))
        flags.update(visible=True, move=0)
        self.assertEqual(study.reach("Fly", height=30, **flags), ("Misty Step", 0))
        self.assertEqual(
            study.sleep(target="gate", height=5, sees=True, feather=False)["allHeld"],
            F(13, 20) ** 3,
        )
        self.assertEqual(
            study.sleep(target="gate", height=10, sees=True, feather=False)["allHeld"],
            0,
        )
        self.assertEqual(
            study.sleep(target="chasme", height=45, sees=True, feather=True)["allHeld"],
            F(4, 25),
        )
        self.assertEqual(
            study.sleep(target="chasme", height=45, sees=False, feather=True)[
                "extraReaction"
            ],
            0,
        )

    def test_falling_on_the_same_turn(self):
        no = (False, False, False, False)
        both = ((False, False, True, False), True, 3)
        empty = (no, False, 0)
        self.assertEqual(study.as_team((both, empty, empty, empty))[-2:], (0, 1))
        self.assertEqual(
            study.as_team((both, (no, True, 0), empty, empty))[-2:], (1, 1)
        )

    def test_control_points(self):
        study.build()
        crew = data(study.PUBLIC / "crew.csv")
        self.assertEqual(len(crew), 4)
        b = {r["pick"]: r for r in crew}
        self.assertEqual(b["Fly"]["fly"], "1")
        self.assertEqual(b["Ref"]["fly"], "0")
        self.assertEqual(b["Dispel Magic"]["dispel"], "1")
        self.assertEqual(b["Hypnotic Pattern"]["pattern"], "1")
        self.assertTrue(all(t["removeCurse"] == "0" for t in crew))
        c = data(study.PUBLIC / "trunk.csv")
        self.assertEqual(len(c), 72)
        for z in c:
            self.assertEqual(int(z["n"]), 400)
            if z["peer"] == "36":
                self.assertEqual(z["by42"], "400")
            self.assertEqual(z["rankEligible"], "False")
        keys = json.loads((study.PUBLIC / "evidence.json").read_bytes())["variants"]
        self.assertEqual(set(keys), set(study.CHOICES))
        self.assertEqual(
            [len({v[i] for v in keys.values()}) for i in range(3)], [1, 3, 1]
        )

    def test_2c_paid(self):
        hearing.run()
        with tempfile.TemporaryDirectory() as path:
            actual = hearing.rerun(Path(path), 2)
            self.assertEqual(
                [{k: str(v) for k, v in row.items()} for row in actual],
                data(hearing.PUBLIC / "city.csv")[:6],
            )
            self.assertEqual(sum(x["paid"] for x in actual), 1)
