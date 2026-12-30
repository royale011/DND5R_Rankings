import unittest
from collections import Counter, defaultdict

from strength import chime_view
from strength.adventure import chime_baseline, chime_confirm
from strength.adventure import veor_results as result
from strength.adventure import veor_trials as trial
from strength.adventure.sortie_results import rows


class Ending(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = result.public()
        cls.records = rows(result.PUBLIC / "outcomes.csv.gz")
        cls.display = chime_view.model()

    def test_scope_and_location(self):
        self.assertFalse(self.audit["basis"]["rankEligible"])
        self.assertEqual((trial.MAIN, trial.CONTROL), ("chapter", "strict"))
        self.assertEqual(self.audit["chapter10"], 3072)
        self.assertTrue(result.location(True, False))
        self.assertTrue(result.location(False, True))
        self.assertFalse(result.location(False, False))
        self.assertRaises(ValueError, result.location, True, True)
        for k, v in {
            "book": "X",
            "level": 19,
            "chapter": 10,
            "target": "Kas",
            "event": "other",
            "card": "4D",
        }.items():
            with self.assertRaisesRegex(ValueError, "not the chapter"):
                result.goal({**result.SCOPE, k: v}, None, None, None)

    def test_same_new_openings_for_both_defenses_and_every_choice(self):
        seeds = {v for batch in trial.SEEDS.values() for v in batch}
        self.assertEqual(len(seeds), 144)
        self.assertFalse(seeds.intersection(chime_baseline.SEEDS + chime_confirm.SEEDS))
        by_seed = defaultdict(set)
        counts = Counter()
        for x in self.records:
            by_seed[int(x["seed"])].add((x["entered"], x["route"]))
            counts[x["plan"], x["enemy"], int(x["seed"])] += 1
        self.assertEqual(set(by_seed), seeds)
        self.assertTrue(all(len(x) == 1 for x in by_seed.values()))
        self.assertEqual(len(counts), len(trial.PLANS) * 2 * len(seeds))
        self.assertEqual(set(counts.values()), {1})
        self.assertEqual((len(self.records), self.audit["pairs"], self.audit["reached"]), (4032, 4032, 60))

    def test_before_payment_and_after_the_turn(self):
        changed = late = 0
        for x in self.records:
            self.assertEqual(int(x["main"]) - int(x["strict"]), int(x["stopped"]))
            self.assertEqual(int(x["used"]), int(x["early"]) + int(x["main"]))
            if x["stopped"] == "1":
                self.assertEqual(x["strictPayment"], "legendary-resistance")
                self.assertEqual(x["payment"], "ritual-ended")
                self.assertEqual(len(x["receipt"]), 64)
                changed += 1
                late += int(x["after"])
            else:
                self.assertFalse(x["receipt"])
            if x["strict"] == "1":
                self.assertEqual(x["spent"], "5")
            if x["entered"] == "0":
                self.assertEqual(x["situation"], "neverwinter-party-incapacitated")
                self.assertFalse(x["firstDeath"])
            self.assertEqual(x["whole"] == "1", x["main"] == "1" and x["dead"] == "0")
        self.assertEqual((changed, late), (794, 494))

    def test_no_count_needed_for_the_probe(self):
        self.assertTrue(all(q["cap"] == 0 and q["pressure"] == 1 for q in trial.questions("probe")))
        self.assertTrue(all(q["tableMode"] == "blind" for k in trial.PLANS for q in trial.questions(k)))
        for r in self.records:
            if r["plan"] == "probe":
                self.assertTrue(int(r["spent"]) <= int(r["casts"]) <= 3)
            if r["plan"] == "three":
                self.assertLessEqual(int(r["spent"]), 3)
            if r["signal"] == "1":
                self.assertEqual(r["plan"], "warn")

    def test_prevented_recovery_and_no_retroactive_change(self):
        earlier = rows(result.PUBLIC / "history.csv")
        self.assertEqual(len(earlier), 576)
        self.assertEqual(sum(int(x["blocked"]) for x in earlier), 28)
        self.assertTrue(
            all(x["oldStrict"] == x["strict"] and x["oldChapter"] == x["chapter"] for x in earlier)
        )
        r = {
            "start": 10,
            "from": [[1, False]] * 4,
            "end": [[0, False]] + [[1, False]] * 3,
            "locked": ["Wizard"],
            "signals": [],
            "events": [
                {"kind": "dropped-to-zero", "id": "Wizard", "at": 10},
                {
                    "kind": "injury",
                    "id": "Wizard",
                    "at": 10,
                    "amount": 3,
                    "before": 1,
                    "hp": 0,
                    "dead": False,
                },
                {"kind": "afterthought", "at": 10, "target": "Wizard", "hit": True},
                {"kind": "recovery-blocked", "id": "Wizard", "at": 12},
                {"kind": "death-save", "id": "Wizard", "at": 12, "face": 20, "hp": 0, "dead": False},
            ],
        }
        x = {"risk": r, "ch": None, "won": False, "occupants": r["end"], "at": 12}
        self.assertEqual(result.health(x)[0], [(0, 1)])
        r["events"][-1]["hp"] = 1
        self.assertRaisesRegex(ValueError, "wrong recovery", result.health, x)

    def test_summary_and_denominators(self):
        sums = defaultdict(Counter)
        for x in self.records:
            for part in ("all", x["part"]):
                k = "/".join([x["plan"], x["enemy"], part])
                sums[k].update({key: int(x[key]) for key in result.STATS})
                sums[k]["n"] += 1
        self.assertEqual(self.display["risk"], {k: dict(c) for k, c in sums.items()})
        self.assertEqual(len(self.display["paired"]), 72)
        self.assertEqual(len(self.display["ties"]), 54)
        for r in sums.values():
            self.assertLessEqual(r["wiped"], r["dead"])
            self.assertLessEqual(r["dead"], r["injured"])
            self.assertLessEqual(r["injured"], r["entered"])
            self.assertLessEqual(r["main"], r["used"])

    def test_common_clock_and_later_exposure(self):
        a = self.display["paired"]["change/dagger/all"]
        self.assertEqual(
            [a[k] for k in ("sharedOld", "sharedNew", "oldLoss", "newLoss")], [9871, 10361, 9881, 24273]
        )
        self.assertEqual((a["deathsOld"], a["deathsNew"], a["deadAdded"], a["later"]), (0, 0, 53, 60))
        b = self.display["paired"]["warn/dagger/all"]
        self.assertEqual((b["strictLost"], b["deadLost"], b["mainAdded"], b["mainLost"]), (5, 49, 12, 1))

    def test_visible_benefit_is_not_automatic_survival(self):
        for enemy in trial.ENEMIES:
            c = self.display["paired"]["cover/" + enemy + "/all"]
            self.assertEqual((c["mainAdded"], c["mainLost"]), (0, 0))
        for label, dead, tie in [("sight", 9, 12), ("cover", 19, 20)]:
            k = label + "/rotten-fate/all"
            self.assertEqual((self.display["risk"][k]["dead"], self.display["ties"][k]["dead"]), (dead, tie))
            self.assertEqual((self.display["risk"][k]["main"], self.display["ties"][k]["main"]), (52, 52))

    def test_tie_effect_checks_gains_and_losses(self):
        for k, d in self.display["ties"].items():
            self.assertEqual(d["n"], self.display["risk"][k]["entered"])
            self.assertEqual(d["main"], self.display["risk"][k]["main"] + d["gained"] - d["lost"])
            self.assertLessEqual(d["gained"] + d["lost"], d["tied"])
            self.assertEqual(d["deaths"], sum(d[x + "Dead"] for x in result.ROSTER))
        k = "change/dagger/all"
        self.assertEqual((self.display["risk"][k]["main"], self.display["ties"][k]["main"]), (21, 34))
