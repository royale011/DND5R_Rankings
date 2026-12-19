import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import shelter_view
from strength.adventure import grid_policy as grid
from strength.adventure import margin_report, margin_sources
from strength.adventure import pursuit_report as prior
from strength.adventure import shelter_audit as audit
from strength.adventure import shelter_breach as hit
from strength.adventure import shelter_column as column
from strength.adventure import shelter_identity as intel
from strength.adventure import shelter_outer as outer
from strength.adventure import shelter_report as report
from strength.adventure import shelter_score as score
from strength.adventure import shelter_style as style
from strength.adventure import shelter_trials as group


def examples(who, series):
    with gzip.open(report.PUBLIC / (who + ".json.gz")) as src:
        groups = json.load(src)
    return {
        (name, k[1], k[2], k[3]): rows
        for (name, k), rows in zip(report.jobs(who), groups, strict=True)
        if name in series
    }


class Shelter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = json.loads((report.PUBLIC / "manifest.json").read_bytes())
        cls.cleric = examples("Cleric", {"group", "outer", "identity", "strike"})
        cls.fighter = examples("Fighter", {"style", "strike", "shop", "bow"})
        cls.old = report.sealed(
            "Cleric", json.loads((prior.PUBLIC / "summary.json").read_bytes())
        )
        cls.step = cls.cleric["group", "two", "pair", "step"]
        cls.stable = cls.old["two", "pair", "step", "square", 48319012]

    def test_one_last_cast_is_not_an_extra_turn(self):
        b = self.stable
        self.assertEqual(score.final_cast(b), "Dimension Door")
        self.assertEqual(score.direct(b), ("YYY", "Y?Y", "Y-Y", "Dimension Door"))
        self.assertEqual(b["paid"][-1][2:], [30, 4, "Dimension Door"])
        for token in [
            "move",
            "late",
            "free",
            "spent",
            "hostile",
            "group",
            "slot",
            "hazard",
        ]:
            r = deepcopy(b)
            if token == "move":
                r["orders"].append([5, "wizard", "z", "withdraw-walk", None, 0])
            if token == "late":
                r["post"]["meeting"] += 6
            if token == "free":
                r["paid"].pop()
            if token == "spent":
                r["goal"]["team"][0][0] = 0
            if token == "hostile":
                r["effects"].append({"type": "pursuit", "at": 30})
            if token == "group":
                r["goal"]["local"]["sites"][0] = "passage-13"
            if token == "slot":
                r["reactions"].append(
                    ["q", "Dimension Door", "countered", "wizard", 30]
                )
            if token == "hazard":
                r["goal"]["local"]["approach"] = 30
            self.assertFalse(score.final_cast(r), token)

    def test_real_and_alternate_expenses(self):
        b = self.old["two", "pair", "step", "square", 48319001]
        alt = self.step[0]
        before = deepcopy(b["end"])
        masks, late, choice = score.report(b, alt)
        self.assertEqual(
            (masks["main"], masks["observed"], late, choice),
            ("YYY", "Y?Y", "", "south"),
        )
        self.assertEqual(b["end"], before)
        self.assertEqual((b["end"][0][7][7], alt["end"][0][7][7]), (1, 0))
        self.assertGreater(alt["post"]["meeting"] - alt["epoch"], 30)
        bad = deepcopy(alt)
        bad["epoch"] += 6
        with self.assertRaises(ValueError):
            score.report(b, bad)
        self.assertFalse(score.compatible("Y?Y", "YY-"))
        self.assertFalse(score.compatible("Y?Y", "-YY"))

    def test_warning_and_ninth_level_payment(self):
        r = next(
            b
            for b in self.cleric["group", "now", "linked", "west"]
            if score.final_cast(b)
        )
        self.assertEqual(score.final_cast(r), "Etherealness")
        self.assertEqual(r["paid"][-1][3:], [9, "Etherealness"])
        forged = deepcopy(r)
        forged["goal"]["local"]["warning"] = None
        self.assertFalse(score.final_cast(forged))
        forged = deepcopy(r)
        forged["finishState"]["escaped"]["feet"][1] = 15
        with self.assertRaises(grid.RangeConflict):
            audit.membership(forged)
        bad = deepcopy(self.step[0])
        bad["paid"].pop()
        with self.assertRaises(ValueError):
            audit.branch(self.old["two", "pair", "step", "square", 48319001], bad)

    def test_no_portrait_no_first_strike(self):
        r = next(
            r
            for r in self.cleric["identity", "now", "linked", "defend"]
            if any(e["type"] == "vessel-test" for e in r["effects"])
        )
        old = self.old["now", "linked", "west", r["q"]["grid"], r["q"]["seed"]]
        intel.audit(old, r)
        v = deepcopy(r)
        next(e for e in v["effects"] if e["type"] == "vessel-test")["asleep"] = True
        with self.assertRaises(ValueError):
            intel.audit(old, v)
        self.assertFalse(
            any(
                e["type"] == "vessel-test"
                for b in self.cleric["identity", "now", "linked", "observe"]
                for e in b["effects"]
            )
        )

    def test_contact_is_not_a_complete_outcome(self):
        v = self.cleric["outer", "two", "pair", "clash"]
        blocked = next(b for b in v if b["prefix"]["reason"] == "no-screen-caster")
        self.assertEqual(score.direct(blocked)[0], "???")
        partial = next(
            b
            for b in v
            if b["prefix"]["reason"] == "wall-lost"
            and b["prefix"]["response"]["loss"]["disabledAt"] is not None
        )
        self.assertEqual(score.direct(partial)[0], "Y?Y")
        r = deepcopy(partial)
        r["prefix"]["response"]["geometry"]["centres"][0] = [22, 0, 0]
        with self.assertRaises(grid.RangeConflict):
            audit.aperture(r)

    def test_surge_and_roll_ownership(self):
        b = self.fighter["strike", "two", "linked", "physical"][0]
        column.audit(b, {})
        v = deepcopy(b)
        next(e for e in v["effects"] if e["type"] == "smash" and e["burst"])["pay"] = 1
        with self.assertRaises(ValueError):
            column.audit(v, {})
        v = deepcopy(b)
        next(e for e in v["effects"] if e["type"] == "smash")["hits"][0]["faces"][
            0
        ] += 1
        with self.assertRaises(ValueError):
            column.audit(v, {})

    def test_style_is_not_a_free_in_fight_switch(self):
        b = self.fighter["style", "two", "dual", "physical"][0]
        hits = [e for e in b["effects"] if e["type"] == "smash"]
        self.assertEqual(sum(e["nick"] for e in hits), 2)
        self.assertEqual(sum(len(e["hits"]) for e in hits), 14)
        v = deepcopy(b)
        next(e for e in v["effects"] if e["type"] == "smash")["style"] = "Dueling"
        with self.assertRaises(ValueError):
            column.audit(v, {})
        with self.assertRaises(ValueError):
            column.chance("Ref", 2, style="dual")
        with self.assertRaises(ValueError):
            column.chance("Barbarian", 2, rapier=True)

    def test_real_bow_stock_and_close_enemy(self):
        b = self.fighter["bow", "two", "linked", "physical"][0]
        column.audit(b, {})
        shots = [e for e in b["effects"] if e["type"] == "smash"]
        self.assertTrue(shots)
        self.assertEqual(shots[-1]["stock"], 20 - sum(len(e["hits"]) for e in shots))
        self.assertTrue(all(e["near"] and e["accuracy"] == 2 for e in shots))
        forged = deepcopy(b)
        next(e for e in forged["effects"] if e["type"] == "smash")["stock"] += 1
        with self.assertRaises(ValueError):
            column.audit(forged, {})
        self.assertLess(
            column.chance("Fighter", 2, style="bow-near"),
            column.chance("Fighter", 2, style="bow-clear"),
        )

    def test_weapon_definitions_and_probability(self):
        self.assertEqual(column.chance("Ref", 4), 0)
        self.assertAlmostEqual(float(column.chance("Fighter", 2)), 0.007814836)
        self.assertAlmostEqual(
            float(column.chance("Fighter", 2, style="duel")), 0.38161213
        )
        self.assertAlmostEqual(
            float(column.chance("Fighter", 2, style="finesse")), 0.64641242
        )
        self.assertAlmostEqual(float(column.chance("Barbarian", 4)), 0.98321828)
        priced = self.fighter["shop", "two", "linked", "mixed"][0]
        self.assertEqual(priced["initialEquipment"][1]["mass"], 8022)
        self.assertNotEqual(
            self.fighter["strike", "two", "linked", "mixed"][0]["initialEquipment"][1][
                "mass"
            ],
            8022,
        )

    def test_matched_net_and_view(self):
        panel = shelter_view.panel()
        base = panel["cases"]["base/Cleric/two/pair/step/square/all"]
        self.assertEqual([base[t]["late"] for t in ("own", "ref")], [17, 7])
        self.assertEqual([base[t]["alt"] for t in ("own", "ref")], [29, 19])
        self.assertEqual(base["main"][-2:], [17.96875, 17.96875])
        self.assertEqual(base["ref"]["ownDead"], 5)
        self.assertEqual(
            panel["cases"]["group/Cleric/two/pair/step/square/all"]["ref"]["ownDead"], 0
        )
        self.assertEqual(shelter_view.page(), shelter_view.PAGE.read_bytes())
        with (report.PUBLIC / "contrasts.csv").open(encoding="utf-8-sig") as src:
            v = next(csv.DictReader(src))
        with self.assertRaises(ValueError):
            margin_sources.load("shelter/contrasts", [v])
        self.assertIn(
            "shelter/contrasts",
            json.loads((margin_report.PUBLIC / "summary.json").read_bytes())["paired"][
                "scopes"
            ],
        )

    def test_rebuild_evidence(self):
        meta = report.run()
        self.assertEqual(meta["groups"]["base"], 13568)
        self.assertEqual(meta["groups"]["base/Teleport"], 206)
        self.assertEqual(meta["groups"]["base/Dimension Door"], 362)
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["ruling"], {"primary": "square", "quarantined": {}})

    def test_rebind_birth_records_and_runtime(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            actors, _ = group.prior.field.build(folder / "build")
            for w in ["Cleric", "Fighter", "Ref", "Barbarian"]:
                parent = group.support.version(group.prior.gate.actor(actors[w]))
                batches = (
                    self.cleric
                    if w == "Cleric"
                    else self.fighter
                    if w == "Fighter"
                    else examples(w, {"outer", "shop", "strike"})
                )
                for stage, gate, route, condition in (
                    {
                        "Cleric": [
                            ("group", "two", "pair", "step"),
                            ("group", "now", "linked", "west"),
                            ("outer", "two", "pair", "clash"),
                            ("identity", "now", "linked", "retreat"),
                        ],
                        "Fighter": [
                            ("strike", "two", "linked", "physical"),
                            ("style", "two", "dual", "physical"),
                            ("bow", "two", "linked", "physical"),
                            ("style", "two", "finesse", "mixed"),
                        ],
                        "Barbarian": [("strike", "two", "linked", "target")],
                        "Ref": [
                            ("shop", "two", "linked", "mixed"),
                            ("outer", "two", "pair", "clash"),
                        ],
                    }
                )[w]:
                    records = batches[stage, gate, route, condition]
                    if stage == "outer":
                        probe = next(
                            b
                            for b in records
                            if b["prefix"]["reason"] == "entered"
                            and (
                                w == "Cleric"
                                or any(
                                    a[1] == "mend-ally"
                                    for a in b["prefix"]["response"]["actions"]
                                )
                            )
                        )
                    elif stage == "group" and gate == "now":
                        probe = next(b for b in records if score.final_cast(b))
                    else:
                        probe = records[0]
                    entry = (
                        group.LAB.base.seal(folder, report.SERIES[stage].driver())
                        / "driver.mjs"
                    )
                    if stage == "outer":
                        actor = outer.child(parent)
                    elif stage == "bow":
                        actor = report.bow.child(parent, w)
                    elif stage == "style":
                        actor = style.profile(parent, route)
                    elif stage in ("group", "identity"):
                        actor = group.child(parent)
                    else:
                        actor = hit.child(parent, w, stage == "shop")
                    spec = self.spec[stage]
                    self.assertEqual(
                        (actor.name, entry.parent.name),
                        (
                            spec["versions"][route if stage == "style" else w],
                            spec["driver"],
                        ),
                    )
                    self.assertEqual(
                        group.prior.field.execute(entry, actor, [probe["q"]], 1),
                        [probe],
                    )
