import json
import unittest
from copy import deepcopy

from strength import captive_view as view
from strength.adventure import captive_audit as audit
from strength.adventure import captive_edition as ed
from strength.adventure import captive_report as report
from strength.adventure import captive_runs as trial
from strength.adventure import captive_signal as alarm
from strength.adventure import grid_policy as grid
from strength.adventure import well_geometry as previous
from strength.adventure.cordon_grants import roll


class CaptiveTests(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(ed.sources(), json.loads((ed.HERE / "captive_sources.json").read_bytes()))
        self.assertEqual(ed.RULES["road"][0], "adventure/adventure-pabtso.json")

    def test_road_outcome_independent_of_h6(self):
        reached = [{"kind": "start", "room": "h6"}]
        for defeat in (True, False):
            self.assertTrue(previous.won_road({"lost": defeat, "front": reached, "goals": [1, None]}))
            self.assertFalse(previous.won_road({"lost": defeat, "front": [], "goals": [None, None]}))
        with self.assertRaises(ValueError):
            previous.won_road({"front": reached, "goals": [None, None]})

    def test_guard_is_an_actual_neighbor(self):
        x = {
            "steps": [],
            "front": [],
            "combat": [],
            "checkpoint": {"guard": {"point": [5, 5, 0]}, "capture": {"square": [0, 0, 0]}},
        }
        for mode in grid.MODES:
            audit.geometry(mode, 1, x)
            other = deepcopy(x)
            other["checkpoint"]["guard"]["point"] = [10, 0, 0]
            with self.assertRaises(grid.RangeConflict):
                audit.geometry(mode, 1, other)

    def test_retreat_is_not_a_retroactive_prisoner(self):
        target = "road-goblin-3"
        x = {
            "q": {"captive": trial.BASE},
            "goals": [1, None],
            "checkpoint": {
                "clear": 45,
                "road": {"lost": False, "started": True, "finished": True},
                "openH6": True,
                "bolted": [target],
                "goers": [target],
                "flight": [{"ready": 1, "living": 1, "run": True}],
                "goblins": [{}] * 4,
                "capture": None,
                "entered": 9900,
                "turns": [],
                "actions": [],
                "finishes": [[i, "cleric", "Sacred Flame", "g" + str(i), 1, 3, 0] for i in range(3)]
                + [[9910, "rogue", "Rapier", target, 3, 11, 0]],
            },
        }
        audit.contact(x, "full")
        x["checkpoint"]["finishes"][-1][0] = 7
        with self.assertRaises(ValueError):
            audit.contact(x, "full")

    def test_unpaid_bonuses_and_next_turn_are_rejected(self):
        def die(n, *args):
            return roll(412, n, "1A-road", *args)

        c = {"guard": {}, "capture": {"wake": 90}, "help": []}
        times = {}
        for k, t in [("location", 90), ("escort", 96)]:
            total = die(20, k, "first") + 5
            c[k] = {
                "at": t,
                "end": t + 6,
                "helper": "rogue",
                "id": "warlock",
                "request": k,
                "mod": 5,
                "edge": 0,
                "first": total - 5,
                "second": None,
                "total": total,
                "passed": total >= 15,
                "bonus": False,
                "d4": 0,
                "dc": 15,
            }
            c["help"].append({"by": "rogue", "target": "warlock", "at": t, "expires": t + 6})
            times[t, "rogue", "road-assist"] = times[t + 6, "warlock", "road-question"] = 1
        audit.interview(c, trial.BASE, die, times)
        fake = deepcopy(c)
        fake["location"].update(d4=2, bonus=True)
        with self.assertRaises(ValueError):
            audit.interview(fake, trial.BASE, die, times)
        c["help"][1].update(at=90, expires=96)
        with self.assertRaises(ValueError):
            audit.interview(c, trial.BASE, die, times)

    def test_message_and_reinforcement_are_distinct(self):
        c = {
            "fled": 21,
            "entered": 9800,
            "goers": [],
            "bolted": ["g"],
            "goblins": [{"id": "g", "hp": 4, "zone": "outer-post", "escaped": True}],
            "alarm": {
                "id": "g",
                "hp": 4,
                "kind": "chief",
                "post": 6021,
                "reached": 6081,
                "heard": 6087,
                "departed": 6147,
            },
            "movements": [
                [21, "junction", "trail"],
                [6021, "trail", "outer-post"],
                [6081, "outer-post", "h8"],
                [6147, "h8", "outer-post"],
            ],
        }
        alarm.verify_alarm(c, "chief")
        for change in ({"entered": 6083}, {"goers": ["g"]}, {"movements": c["movements"][:-1]}):
            with self.assertRaises(ValueError):
                alarm.verify_alarm({**c, **change}, "chief")

    def test_no_branch_conditioned_on_delivery(self):
        c = {"capture": None, "flight": [], "clear": 60, "escort": {"passed": False}}
        for name in trial.BASIC:
            self.assertEqual(
                trial.trigger(name, {"checkpoint": c, "delivered": True}),
                trial.trigger(name, {"checkpoint": c, "delivered": False}),
            )
        self.assertFalse(trial.trigger("blunt", {"checkpoint": c}))
        self.assertTrue(trial.trigger("clear", {"checkpoint": c}))

    def test_roll_up_public_routes(self):
        r = report.data(report.PUBLIC / "routes.csv.gz")
        for v in r:
            for k in ("level", "seed", *report.NUMBERS):
                v[k] = int(v[k])
        for rebuilt, name in zip(report.summarize(r), ("teams", "paired", "effects"), strict=True):
            self.assertEqual(
                [{k: str(z) for k, z in t.items()} for t in rebuilt],
                report.data(report.PUBLIC / (name + ".csv")),
            )
        with self.assertRaises(ValueError):
            report.summarize(r + r[-1:])

    def test_same_map_repeated_with_both_rulers_and_public_page(self):
        self.assertEqual(view.render(), view.PAGE.read_bytes())
        p = report.data(report.PUBLIC / "paired.csv")
        for x in p:
            self.assertEqual(int(x["gain"]) - int(x["loss"]), int(x["deliveredNet"]))
            self.assertLessEqual(int(x["low"]), int(x["deliveredNet"]))
            self.assertGreaterEqual(int(x["high"]), int(x["deliveredNet"]))

    def test_later_departure_does_not_buy_a_new_check(self):
        seed = 116221001
        first = roll(seed, 20, "crag-deal", "medicine", "h6", "cleric", "rogue", 1)
        sample = {
            "q": {"seed": seed},
            "log": [
                {
                    "type": "aid",
                    "scene": "h6",
                    "id": "cleric",
                    "target": "rogue",
                    "die": first,
                    "time": 417,
                    "order": 1,
                    "kit": False,
                }
            ],
        }
        moved = deepcopy(sample)
        moved["log"][0]["time"] += 180
        self.assertEqual(previous.care_dice(sample), previous.care_dice(moved))
        moved["log"].append(dict(moved["log"][0]))
        with self.assertRaises(ValueError):
            previous.care_dice(moved)

    def test_companions_check_individually_against_the_same_lowest_dc(self):
        from strength.adventure.captive_sentries import exact

        rogue = {"mod": 7, "armor": "Leather Armor"}
        other = {"mod": 2, "armor": "Scale Mail"}
        self.assertEqual(sum(exact([rogue, other]).values()), 1)
        self.assertGreater(exact([rogue])[3], exact([rogue, other], True)[3])
        self.assertGreater(exact([rogue, other], True)[3], exact([rogue, other])[3])
        self.assertEqual(round(float(exact([rogue])[3]) * 100, 2), 62.07)

    def test_shared_initiative_is_not_an_extra_attack(self):
        from strength.adventure.captive_order import audit_initiative

        ids = [f"road-goblin-{i}" for i in range(1, 5)]

        def face(who, stream):
            return [stream, 1, 0, 0, 3, 11, "road", 0, who, "initiative"]

        x = {
            "q": {"seed": 1},
            "checkpoint": {
                "openH6": False,
                "goers": [],
                "initiative": [
                    {
                        "room": "road",
                        "who": v,
                        "type": "Goblin",
                        "source": ids[0],
                        "faces": [11],
                        "penalty": False,
                    }
                    for v in ids
                ],
            },
            "addressed": [face(ids[0], "shared")] + [face(p, p) for p in audit.PEOPLE for _ in range(2)],
            "log": [],
        }
        self.assertEqual(audit_initiative(x), 3)
        y = deepcopy(x)
        y["addressed"].append(face(ids[1], "shared"))
        with self.assertRaises(ValueError):
            audit_initiative(y)
        x["checkpoint"]["initiative"][2]["faces"] = [19]
        with self.assertRaises(ValueError):
            audit_initiative(x)

    def test_output_checks_after_timing_and_equipment_correction(self):
        for row in report.data(report.PUBLIC / "timing.csv"):
            self.assertEqual(
                int(row["differentFaces"]) + int(row["differentDelivery"]) + int(row["differentDeaths"]), 0
            )
            self.assertEqual(row["sameCombat"], "256")
        expected = report.data(report.PUBLIC / "group-paired.csv")
        cases = [r for r in expected if r["arm"] == "group-ordinary" and r["part"] == "all"]
        self.assertEqual(
            {(int(r["level"]), r["grid"]) for r in cases}, {(l, m) for l in (1, 2) for m in grid.MODES}
        )
        self.assertTrue(all(int(r["high"]) > 0 > int(r["low"]) for r in cases))

    def test_genuine_slot_expenditure(self):
        from strength.adventure import captive_resource as cost

        self.assertFalse(cost.public()["rankEligible"])
        for r in report.data(report.PUBLIC / "spells.csv"):
            self.assertEqual(int(r["conserved"]) - int(r["delivered"]), int(r["up"]) - int(r["down"]))
            self.assertEqual(int(r["safeDelta"]) + int(r["deadDelta"]) + int(r["missingDelta"]), 0)
            self.assertEqual(int(r["safeDelta"]), int(r["seatDelta"]) + int(r["othersDelta"]))
            self.assertLessEqual(int(r["changed"]), int(r["n"]))
            self.assertLessEqual(int(r["withMore"]), int(r["flightGains"]))
