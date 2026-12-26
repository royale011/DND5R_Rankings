"""A scouting report, engaging the defence and completing the mission are distinct events."""

import csv
import gzip
import json
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from strength.adventure import fort_access as access
from strength.adventure import fort_company as company
from strength.adventure import fort_map as board
from strength.adventure import fort_report as report
from strength.adventure import fort_trials as trial
from strength.adventure import grid_policy
from strength.adventure.chapter_hands import helpers
from strength.adventure.fort_orders import Clock, Evidence
from strength.adventure.fort_units import ROOF, Control, G, M, R, helper
from strength.adventure.live_pilot import sha
from strength.adventure.militia_hands import Aid
from strength.adventure.station_events import HOSTILES
from strength.storage import ROOT

ROOTS = ROOT / "docs/work-notes/fort-20261219"


class Rules(TestCase):
    def test_spotting_and_alarm_dont_let_both_sides_act(self):
        for a, b in (("hall", "intervention"), ("intervention", "hall")):
            c = Clock()
            c.event("warned", 0)
            c.event("alarm", 1)
            self.assertIsNone(c.start)
            with self.assertRaises(ValueError):
                c.claim("siege", 2)
            c.event(a, 3)
            c.claim("siege", 4)
            c.event(b, 4)
            self.assertEqual(c.start, 3)
            with self.assertRaises(ValueError):
                c.claim("siege", 4)
            c.claim("siege", 5)
            with self.assertRaises(ValueError):
                c.event("hall", 2)
        early = Clock()
        early.event("intervention", 99)
        early.claim("siege", 102)
        self.assertFalse(early.failed)
        late = Clock()
        late.event("warned", 100)
        self.assertTrue(late.failed)

    def test_witness_attribution_ties_and_expiry(self):
        a = Evidence()
        a.notice(0, 2, "cast")
        a.notice(1, 2, "hurt", seen=False)
        a.notice(1, 2, "blocked", attributed=False)
        self.assertGreater(a.rank(0, 2), a.rank(1, 2))
        self.assertLess(a.rank(0, 2, distance=30), a.rank(1, 2, distance=5))
        self.assertLess(a.rank(0, 2), a.rank(1, 2, gripped=True))
        self.assertEqual(a.rank(0, 2, policy="effect"), a.rank(1, 2, policy="effect"))
        a.notice(1, 2, "revived")
        self.assertGreater(a.rank(1, 3), a.rank(0, 3))
        self.assertGreater(a.rank(0, 3, policy="cast"), a.rank(1, 3, policy="cast"))
        self.assertEqual(a.rank(1, 4), a.rank(0, 4))

    def test_whole_batch_fallback_and_conflict(self):
        receipt, choice = board.verify()
        self.assertEqual(choice, {"primary": "square", "quarantined": {}})
        corrupt = deepcopy({k: dict(enumerate(v)) for k, v in receipt.items()})
        corrupt["square"][23][1][1] += 5
        self.assertEqual(grid_policy.choose(corrupt, board.check)["primary"], "alternating")
        corrupt["alternating"][23][1][1] += 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(corrupt, board.check)

    def test_parity_and_wall(self):
        points = ((-8, -6), (-7, -5), (-6, -4))
        self.assertEqual(board.travel("square", points), (10, 0))
        a, p = board.travel("alternating", points[:2])
        b, q = board.travel("alternating", points[1:], carry=p)
        self.assertEqual((a, b, q), (5, 10, 0))
        with self.assertRaises(ValueError):
            board.travel("square", ((-1, -1), (0, 0)))
        self.assertIsNone(board.ray((-7, -5), (0, 6)))
        self.assertIsNotNone(board.ray((0, -5), (0, 5)))
        for delta, ft in ((0, 15), (9, 60), (17, 100), (18, 105)):
            self.assertEqual(
                min(
                    board.between("square", (x, y - delta), 1, t, 2)
                    for x, y in board.PARTY
                    for t in board.DEMONS
                ),
                ft,
            )

    def test_reward_delivery(self):
        self.assertEqual(company.delivery(("ring", "wand"), 2, 2, 1), ("ring",))
        self.assertEqual(company.delivery(("ring",), 1, 0, 0), ())
        with self.assertRaises(ValueError):
            company.delivery(("ring", "ring"), 2, 2, 2)
        with self.assertRaises(ValueError):
            company.delivery(("ring",), 1, 0, 1)


class Battle(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panels, cls.ruler = trial.fields()
        guard, guide = [helper(Aid(x)) for x in helpers()]
        caster = guide._replace(
            kit=guide.kit._replace(
                origin=guide.kit.origin._replace(
                    aid=Aid(
                        guide.kit.origin.aid.hand._replace(cls="Wizard", slots=(4, 3, 3, 3, 2, 1, 1)),
                        heal=5,
                        mass=5,
                    )
                ),
                controls=(("Wall of Force", 18),),
            ),
            training=(("Wizard", 13),),
            dc=18,
            spells=("Healing Word", "Mass Healing Word", "Disintegrate"),
            trick="Ray of Frost",
        )
        cls.cards = (caster, guard, guide, guide)
        cls.more = (*cls.cards, guard._replace(training=(("Fighter", 13),)), caster)

    def game(self, seed=521, **kw):
        return trial.Encounter(self.cards, seed, "square", self.panels["square"], Control(**kw), trace=True)

    def test_same_dice_after_unopposed_scouting(self):
        a, b = self.game(), self.game(gap=12)
        self.assertEqual(a.play(), b.play())
        self.assertEqual(a.dice.cache, b.dice.cache)
        self.assertEqual(a.clock.start, 0)
        self.assertEqual(b.station.elapsed - a.station.elapsed, 12)
        self.assertEqual(b.clock.start, 12)
        late = self.game(gap=100)
        self.assertEqual(late.play()["stop"], "deadline")
        self.assertTrue(late.station.failed)
        self.assertFalse(late.clock.acted)

    def test_dice_only_repeat_on_a_new_replay(self):
        g = self.game()
        g.roll("recheck")
        g.roll("recheck")
        self.assertEqual(len(g.dice.cache), 2)
        self.assertEqual(g.address("recheck"), "fort/0/None/recheck/repeat/2")

    def test_only_visible_revive_is_evidence(self):
        g = self.game()
        p, q = g.party[:2]
        who = g.enemy[M]
        self.assertTrue(g.sight(who, p))
        q.pos = (-6, 9)
        self.assertFalse(g.sight(who, q))
        g.notify(p, "cast")
        g.notify(p, "revived", q)
        self.assertNotIn(0, g.sign[M].impact)
        self.assertIn(0, g.sign[M].cast)
        q.pos = (-2, -4)
        g.notify(p, "revived", q)
        self.assertIn(0, g.sign[M].impact)

    def test_mobility_is_distinct_from_action(self):
        g = self.game()
        p = g.party[0]
        for condition, mobile, impaired in (
            ("word", True, True),
            ("ki", True, True),
            ("wand", False, True),
            ("Hypnotic Pattern", False, False),
            ("Hold Monster", False, True),
        ):
            g.disable(p, (condition, G[0], 16))
            g.turn_start(p)
            self.assertEqual((p.awake, p.can_move, p.impaired), (False, mobile, impaired))
            self.assertEqual(bool(p.move), mobile)
        p.stun = None
        p.stopped_by = G[0]
        g.turn_start(p)
        self.assertTrue(p.awake)
        self.assertFalse(p.can_move)
        p.stopped_by = None
        p.held[G[0]] = 15
        self.assertFalse(p.can_move)
        g.disable(g.enemy[G[0]], ("ki", 1, 0))
        self.assertTrue(p.can_move)

    def test_main_and_bonus_share_one_slot_mass_raises_two(self):
        g = self.game()
        h, a, b, _ = g.party
        g.unplayed = {2}
        for q in (a, b):
            q.life.harm(q.hp)
        h.main = True
        g.aid_allies(h)
        self.assertTrue(a.hp and b.hp)
        self.assertEqual(h.used, [("Mass Healing Word", 3)])
        self.assertTrue(h.main)
        self.assertFalse(h.bonus)
        self.assertFalse(g.cast(h, "Disintegrate", 6, "ray"))
        h.check()
        self.assertFalse(g.command_reach(h, 60))
        self.assertEqual(g.record["raised"], 2)

    def test_separate_glabrezu_and_tower(self):
        f = self.game()
        f.enemy[G[0]].debit("stun")
        self.assertEqual(f.enemy[G[1]].stock["stun"], 1)
        self.assertEqual(f.enemy[M].hp, 150)
        self.assertEqual(f.enemy[G[1]].hp, 100)
        self.assertNotIn(ROOF[0], f.enemy)
        f.tick = 2
        for uid in HOSTILES["S1"]:
            f.enemy[uid].life.kill("test")
        f.check_progress()
        self.assertFalse(f.pending)
        f.enemy[R].life.kill("test")
        f.check_progress()
        self.assertEqual(f.enemy[ROOF[0]].hp, 220)
        self.assertEqual(set(f.pending), set(ROOF))
        self.assertFalse(f.open_office())
        self.assertFalse(f.arrivals(f.enemy["Omina"]))
        self.assertTrue(f.arrivals(f.enemy[ROOF[0]]))
        self.assertFalse(f.enemy[ROOF[0]].ready)
        f.audit()

    def test_fill_and_use_stored_spell_exactly_once(self):
        g = company.Company(self.more, 138, "square", self.panels["square"], "both")
        g.prelude()
        self.assertEqual(g.stored, 5)
        self.assertEqual(g.donor.used.count(("Wall of Force", 5)), 1)
        self.assertEqual(g.charges, 7)
        p = g.ring
        p.pos = (0, 1)
        self.assertTrue(g.offense(p, [g.enemy[R]]))
        self.assertEqual(g.force, R)
        self.assertFalse(g.stored)
        g.release(p)
        self.assertIsNone(g.force)
        self.assertFalse(g.offense(p, [g.enemy[R]]))
        self.assertFalse(p.used)
        g.donor.check()

    def test_access_needs_real_success_and_cost(self):
        g = self.game()
        g.tick = 1
        with self.assertRaises(ValueError):
            access.examine(g, {"clear": 1, "met": 0})
        for unit in HOSTILES["S1"] + HOSTILES["S2"] + HOSTILES["S5"]:
            g.station.defeat(unit)
        g.roll = lambda *args: 20
        out = access.examine(g, {"clear": 1, "met": 0})
        self.assertEqual((out["force1"], out["rayRank"], out["key"]), (1, 6, 1))
        self.assertEqual(out["allOptions"], 1)
        self.assertEqual(g.party[0].used, [("Disintegrate", 6)])
        g.soldiers[0].kill("dead")
        self.assertEqual(access.examine(g, {"clear": 1, "met": 0})["noCommander"], 1)

    def test_six_people_are_not_recorded_as_four(self):
        game = company.Company(self.more, 423, "square", self.panels["square"], "six")
        row = game.play()
        counts = Counter({"stop-" + row.pop("stop"): 1})
        counts.update(row)
        report.check(counts, 1, 6)
        with self.assertRaises(ValueError):
            report.check(counts, 1, 4)
        counts["dead"] += 1
        with self.assertRaises(ValueError):
            report.check(counts, 1, 6)


class EvidenceFiles(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((ROOTS / "audit.json").read_bytes())

    def test_all_files_and_versions(self):
        audit = self.audit
        self.assertFalse(audit["rankEligible"])
        self.assertEqual(report.verify()["runs"].keys(), set(report.STUDIES))
        self.assertEqual(audit["sources"], sha(report.PINS.read_bytes()))
        self.assertEqual(audit["hands"], trial.SIGNATURE)
        self.assertEqual(audit["selection"], trial.fields()[1])
        for path, h in audit["program"].items():
            self.assertEqual(sha((report.HERE / path).read_bytes()), h, path)
        for name, count, h in audit["files"]:
            b = (ROOTS / name).read_bytes()
            self.assertEqual(sha(b), h)
            text = (gzip.decompress(b) if name.endswith(".gz") else b).decode("utf-8-sig")
            self.assertEqual(sum(1 for _ in csv.DictReader(text.splitlines())), count, name)

    def test_matched_games_and_contacts(self):
        n_jobs = {"screen": 1096, "verify": 28, "roster": 56, "company": 56}
        for name, num in n_jobs.items():
            groups, n, arms = report.inputs_tag(name)
            self.assertEqual(num * len(arms) * 2 * len(groups) * n, self.audit["games"][name])
        a = self.audit["witnesses"]
        for slot in ("Monk", "Barbarian"):
            tested = a[slot + "/" + slot]
            ref = a[slot + "/Ref"]
            self.assertEqual(tested["seed"], ref["seed"])
            self.assertEqual(tested["lineup"][-1], ref["lineup"][-1])
        x = a["Barbarian/Barbarian"]
        self.assertEqual(x["result"]["allied"], 1)
        self.assertEqual(x["result"]["raised"], 5)
        self.assertEqual(x["result"]["turn"], 15)
        self.assertEqual(x["result"]["combatRounds"], 12)
        self.assertEqual(sum(1 for row in x["story"] if row[2] == "land"), 3)
        self.assertEqual([sum(len(p["uses"]) for p in x["people"]), x["result"]["slots"]], [9, 9])
        y = a["Monk/Monk"]
        self.assertEqual(y["gateHP"], 80)
        self.assertEqual(y["result"]["met"], 0)
        self.assertEqual(y["access"]["force1"], 1)

    def test_progress_and_separate_sensitivity(self):
        with (ROOTS / "stages.csv").open(encoding="utf-8-sig") as f:
            stages = {(r["study"], r["anchor"], r["arm"]): r for r in csv.DictReader(f)}
        for anchor in ("Ref", "Bard"):
            raw = stages["screen", anchor, "standard"]
            self.assertEqual((int(raw["n"]), int(raw["refN"])), (547 * 128, 128))
            self.assertEqual(int(raw["allied"]), 0)
        for v in stages.values():
            self.assertLessEqual(int(v["allied"]), int(v["forceAllied"]))
            self.assertLessEqual(int(v["forceAllied"]), int(v["forceOrRay"]))
            self.assertLessEqual(int(v["forceOrRay"]), int(v["clear"]))
        for arm, raw in (("standard", 14), ("long", 331)):
            self.assertEqual(int(stages["roster", "mobile", arm]["allied"]), raw)
        with (ROOTS / "history.csv").open(encoding="utf-8-sig") as f:
            current = list(csv.DictReader(f))
        with report.HISTORY.open(encoding="utf-8-sig") as f:
            prior = list(csv.DictReader(f))
        self.assertEqual(current[: len(prior)], prior)
        for v in current[len(prior) :]:
            self.assertEqual(sum(int(v[t]) for t in report.LABELS), int(v["n"]))

    def test_held_out_formation_changes(self):
        with (ROOTS / "matches.csv").open(encoding="utf-8-sig") as f:
            matches = list(csv.DictReader(f))
        with (ROOTS / "confirmation.csv").open(encoding="utf-8-sig") as f:
            means = {(v["batch"], v["mode"], v["metric"]): v for v in csv.DictReader(f)}
        self.assertEqual(len(matches), 12)
        for row in matches:
            n = int(row["n"])
            counts = {f"{i:04b}": int(row[f"s{i:04b}"]) for i in range(16)}
            self.assertEqual(sum(counts.values()), n)
            bucket = means[row["batch"], row["mode"], row["metric"]]
            for i, tag in enumerate(("RogueA", "RefA", "RogueB", "RefB")):
                self.assertEqual(int(bucket[tag]), sum(v for k, v in counts.items() if k[i] == "1"))
            self.assertEqual(int(bucket["net"]), int(bucket["change"]) - int(bucket["reference"]))
            self.assertGreaterEqual(float(bucket["pairedSE"]), 0)
        with self.assertRaises(ValueError):
            report.confirmation_table([], ("square", "alternating"))
