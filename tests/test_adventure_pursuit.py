import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import pursuit_view
from strength.adventure import grid_policy as grid
from strength.adventure import margin_report, margin_sources
from strength.adventure import pursuit_audit as audit
from strength.adventure import pursuit_report as report
from strength.adventure import pursuit_score as score
from strength.adventure import pursuit_support as extra
from strength.adventure import pursuit_trials as main


class Pursuit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((report.PUBLIC / "manifest.json").read_bytes())
        cls.batches = {}
        for who in ("Cleric", "Ref"):
            cases = json.loads(
                gzip.decompress((report.PUBLIC / (who + ".json.gz")).read_bytes())
            )
            for (_, key), rows in zip(report.cases(who), cases, strict=True):
                cls.batches[key] = rows

    def case(self, method="walk", opt="west", who="Cleric", gate="two", n=0):
        return self.batches[who, gate, method, opt][n]

    def test_start_at_first_attempt(self):
        orders = [[4, "rogue", "x", "dagger-body", "slab-body", 0]]
        self.assertEqual(audit.origins([], [])["start"], None)
        self.assertEqual(audit.origins(orders, [])["start"], 24)
        earlier = [{"at": 12, "type": "workshop-contact"}]
        self.assertEqual(audit.origins(orders, earlier)["deadline"], 42)
        self.assertIsNone(audit.origins(orders, earlier, True)["deadline"])
        early = deepcopy(self.case())
        gate = self.case(gate="after")
        self.assertEqual(early["orders"][:8], gate["orders"][:8])
        self.assertEqual((audit.clock(early), audit.clock(gate)), (30, 42))
        early["watch"]["start"] += 12
        with self.assertRaises(ValueError):
            audit.clock(early)

    def test_lanes_and_unresolved_are_distinct(self):
        g = deepcopy(self.case()["goal"])
        g["team"] = [[1, False, False]] * 4
        g["disabled"] = True
        g["mageFree"] = False
        r = g["local"]
        r.update(
            sites=[audit.SOUTH] * 3 + [audit.NORTH], following=False, embodied=False
        )
        self.assertEqual(score.judge(g, 20), ("YYY", "Y-Y", "YYY"))
        r.update(following=True, approach=25)
        self.assertEqual(score.judge(g, 20)[0], "Y?Y")
        r.update(approach=30)
        self.assertEqual(score.judge(g, 20)[0], "Y-Y")
        r.update(sites=[audit.NORTH] * 4, embodied=True)
        self.assertEqual(score.judge(g, 20)[0], "Y?Y")

    def test_pursuit_requires_inherited_ability(self):
        b = deepcopy(
            next(
                b
                for b in self.batches["Cleric", "now", "walk", "west"]
                if any(e["type"] == "north" and e["rank"] for e in b["effects"])
            )
        )
        audit.expenses(b)
        audit.geometry(b["q"]["grid"], 0, b)
        e = next(e for e in b["effects"] if e["type"] == "north" and e["rank"])
        e["pace"]["sees"] = False
        with self.assertRaises(grid.RangeConflict):
            audit.geometry(b["q"]["grid"], 0, b)
        b["finishState"]["slots"] = [4, 3, 3, 3, 3, 1, 1, 1, 1]
        with self.assertRaises(ValueError):
            audit.expenses(b)

    def test_door_and_fallback(self):
        b = deepcopy(self.case())
        grid0 = b["q"]["grid"]
        audit.geometry(grid0, 0, b)
        first = next(x for x in b["effects"] if x["type"] == "pursuit")
        self.assertEqual(first["extra"], 5)
        first["extra"] = 0
        both = {
            "square": {1: b, 2: self.case(n=1)},
            "alternating": {1: self.case(n=64), 2: self.case(n=65)},
        }
        chosen = grid.choose(both, audit.geometry)
        self.assertEqual(chosen["primary"], "alternating")
        self.assertEqual(len(chosen["quarantined"]["square"]), 1)
        both["alternating"][1] = b
        with self.assertRaises(grid.RangeConflict):
            grid.choose(both, audit.geometry)

    def test_quarantine_does_not_export_other_square_rows(self):
        rows = {
            (s, g, n): n for s in ("Cleric", "Ref") for g in grid.MODES for n in (1, 2)
        }
        verdict = {
            "primary": "alternating",
            "quarantined": {"square": [["Cleric/1", "range"]]},
        }
        kept = report.accepted(rows, verdict)
        self.assertEqual(len(kept), 4)
        self.assertEqual({k[1] for k in kept}, {"alternating"})
        with self.assertRaises(ValueError):
            report.accepted({}, verdict)

    def test_priority_and_witness(self):
        a = self.case(n=11)
        b = self.case("pair", n=11)
        self.assertEqual(a["q"]["seed"], 48319012)
        self.assertTrue(a["end"][1][3])
        self.assertTrue(all(u[2] for u in b["end"]))
        self.assertTrue(score.before_contact(b))
        self.assertFalse(score.before_contact(a))
        self.assertEqual(score.raw(b)[0][1], "?")
        with self.assertRaises(ValueError):
            score.witness(a, self.case("linked", n=11))
        fake = deepcopy(b)
        fake["prefix"]["doors"].pop()
        with self.assertRaises(ValueError):
            score.witness(a, fake)
        fake = deepcopy(b)
        fake["post"]["meeting"] += 6
        self.assertFalse(score.before_contact(fake))

    def test_link_and_price(self):
        b = deepcopy(self.case("linked"))
        audit.expenses(b)
        b["prefix"].pop("shard")
        with self.assertRaises(ValueError):
            audit.expenses(b)
        b = deepcopy(self.case("linked"))
        b["withdrawal"]["arrivals"].pop()
        with self.assertRaises(ValueError):
            audit.geometry("square", 0, b)
        b = deepcopy(self.case("walk", "veil"))
        self.assertTrue(any(e[-2:] == [8, "Etherealness"] for e in b["prepaid"]))
        self.assertNotIn("screen", b["prefix"])
        self.assertNotIn("shard", b["prefix"])

    def test_opposite_wall_and_common_dice(self):
        for east, west in zip(
            self.batches["Cleric", "two", "walk", "east"],
            self.batches["Cleric", "two", "walk", "west"],
            strict=True,
        ):
            self.assertTrue(all(v["target"] == "pillar-east" for v in east["checks"]))
            self.assertEqual(
                [v["face"] for v in east["checks"]], [v["face"] for v in west["checks"]]
            )
        bad = deepcopy(self.case("walk", "east"))
        bad["checks"][0]["target"] = "pillar-west"
        with self.assertRaises(grid.RangeConflict):
            audit.geometry("square", 0, bad)

    def test_silence_cannot_hide_its_own_cast(self):
        pool = self.batches["Cleric", "two", "pair", "hush"]
        self.assertTrue(any("volley" not in b for b in pool))
        v = deepcopy(next(b for b in pool if "volley" in b))
        self.assertEqual(len(v["prefix"]["shots"]), 0)
        self.assertEqual(score.raw(v), ("???",) * 3)
        self.assertEqual(len(v["volley"]["log"]), 6)
        audit.volley(v)
        v["volley"]["log"].append({})
        with self.assertRaises(ValueError):
            audit.volley(v)
        self.assertTrue(
            all(
                "volley" in b and "silence" not in b["prefix"]["alert"]
                for b in self.batches["Ref", "two", "pair", "hush"]
            )
        )

    def test_all_outputs_and_reversals(self):
        meta = report.execute()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(
            meta["executions"],
            (len(list(extra.schedule())) + len(list(main.schedule()))) * 128,
        )
        self.assertGreater(meta["outerInterruptions"], 0)
        self.assertEqual(meta["ruling"], {"primary": "square", "quarantined": {}})
        self.assertIn(
            "pursuit/pairs",
            json.loads((margin_report.PUBLIC / "summary.json").read_bytes())["paired"][
                "scopes"
            ],
        )
        with (report.PUBLIC / "pairs.csv").open(encoding="utf-8-sig") as src:
            row = next(csv.DictReader(src))
        with self.assertRaises(ValueError):
            margin_sources.load("pursuit/pairs", [{**row, "condition": "mixed"}])
        self.assertEqual(pursuit_view.page(), pursuit_view.PAGE.read_bytes())

    def test_rebuild_two_sealed_paths(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            actors, _ = main.field.build(root / "construction")
            opened = main.gate.actor(actors["Cleric"])
            for stage, source, make, targets in [
                (
                    "main",
                    main,
                    main.child,
                    [self.case(), self.case("linked"), self.case("walk", "veil")],
                ),
                (
                    "extra",
                    extra,
                    extra.version,
                    [
                        self.case("pair", "step"),
                        self.case("walk", "east"),
                        self.case("pair", "last"),
                        self.case("pair", "clash"),
                        self.case("pair", "hush"),
                    ],
                ),
            ]:
                p = make(opened)
                driver = main.LAB.base.seal(root, source.driver()) / "driver.mjs"
                self.assertEqual(
                    (p.name, driver.parent.name),
                    (
                        self.meta[stage]["versions"]["Cleric"],
                        self.meta[stage]["driver"],
                    ),
                )
                self.assertEqual(
                    main.field.execute(driver, p, [b["q"] for b in targets], 1), targets
                )
