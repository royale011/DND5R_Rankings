"""Protection by objective, real turn boundaries and paired distance rules."""

import csv
import gzip
import json
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import grid_policy
from strength.adventure import station_breach as breach
from strength.adventure import station_grid as geometry
from strength.adventure import station_lines as lines
from strength.adventure import station_pressure as pressure
from strength.adventure import station_report as report
from strength.adventure import station_trials as study
from strength.adventure.chapter_hands import Hand, helpers
from strength.adventure.inquiry_cards import Seat
from strength.adventure.militia_hands import Aid
from strength.adventure.pyarados import COURT, INSIDE, NOR
from strength.adventure.rescue_targets import Casualty, Ruling, rolls_saves
from strength.adventure.social_roster import COLUMNS, actor
from strength.adventure.station_attention import Read
from strength.adventure.station_cards import PATTERN, WALL, Kit
from strength.adventure.station_controls import Entry, methods
from strength.adventure.station_events import HOSTILES, REFUGE, START_HP, Station
from strength.adventure.station_hall import Battle, Siege, Targets, round_
from strength.adventure.station_link import continuation
from strength.adventure.station_party import Yard, tables
from strength.adventure.tier_three_cards import Entry as Body
from strength.adventure.trail_cards import Supply
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/station-20261219"


class Fixed:
    def __init__(self, values=None, face=12):
        self.values = values or {}
        self.face = face
        self.calls = []

    def d(self, key, n=20):
        self.calls.append(key)
        return self.values.get(key, min(n, self.face))

    def damage(self, key, n, faces):
        return self.values.get(key, n * min(self.face, faces))


class Objectives(TestCase):
    def test_unlabeled_members_are_individuals(self):
        s = Station()
        self.assertEqual(len(set(map(id, s.roster.values()))), 14)
        for i, name in enumerate(REFUGE):
            x = s.roster[name]
            x.harm(4)
            self.assertTrue(x.dying)
            self.assertFalse(x.dead)
            if not i:
                x.death_save(20)
            elif i == 1:
                x.stabilize()
        self.assertEqual(s.roster[REFUGE[0]].hp, 1)
        self.assertTrue(s.roster[REFUGE[1]].stable)
        self.assertTrue(s.roster[REFUGE[2]].dying)
        with self.assertRaises(ValueError):
            s.report(locals_safe=6)
        self.assertFalse(rolls_saves(objective=False))
        self.assertTrue(rolls_saves(objective=False, character=True, ruling=Ruling.INSTANT))
        self.assertFalse(rolls_saves(objective=True, ruling=Ruling.INSTANT))

    def test_death_stable_and_massive(self):
        x = Casualty(4, 4, True)
        x.harm(7)
        self.assertTrue(x.dying)
        x.death_save(1, 15)
        self.assertEqual(x.failed, 2)
        for i in (8, 13, 18):
            x.death_save(i, 2)
        self.assertEqual((x.failed, x.passed, x.stable), (0, 0, True))
        with self.assertRaises(ValueError):
            x.death_save(20)
        x.harm(1, critical=True)
        self.assertTrue(x.dying)
        self.assertEqual(x.failed, 2)
        x.death_save(3)
        self.assertTrue(x.dead)
        self.assertFalse(x.heal(1))
        y = Casualty(4, 4, True)
        y.harm(8)
        self.assertEqual(y.cause, "massive")
        z = Casualty(4, 4, True, Ruling.INSTANT)
        z.harm(4)
        self.assertEqual(z.cause, "instant")

    def test_printed_event_trumps_an_intermediate_state(self):
        s = Station(elapsed=99)
        x = s.roster[REFUGE[-1]]
        x.harm(4)
        x.stabilize()
        self.assertFalse(s.failed)
        s.advance(1)
        self.assertTrue(s.failed and all(a.dead for a in s.roster.values()))
        self.assertEqual(x.cause, "unopposed")
        self.assertFalse(s.active)
        self.assertEqual(s.report(met=True)["state"], "lost-commander")
        with self.assertRaises(ValueError):
            s.intervene()
        other = Station(elapsed=99)
        other.aid()
        other.advance(1)
        self.assertFalse(other.failed)
        self.assertEqual(other.aid_at, 99)
        self.assertEqual(other.report(met=True)["state"], "pending")

    def test_retreat_cannot_heal_prior_injury(self):
        s = Station()
        a = s.roster[COURT[0]]
        a.harm(35)
        s.intervene()
        self.assertEqual(a.hp, 30)
        self.assertEqual(s.roster[COURT[1]].hp, 49)
        a.heal(31)
        s.intervene()
        self.assertEqual(a.hp, 61)
        with self.assertRaises(ValueError):
            s.retreat(COURT[1], out_of_reach=False)
        self.assertEqual([START_HP[k] for k in HOSTILES["S1"]], [100, 100, 150])
        self.assertEqual([START_HP[k] for k in HOSTILES["S5"]], [81, 136, 220])

    def test_roof_activation_and_negotiation(self):
        s = Station()
        s.intervene()
        with self.assertRaises(ValueError):
            s.roof("cleared")
        for f in HOSTILES["S1"]:
            s.defeat(f)
        self.assertIsNone(s.roof_reason)
        s.defeat("rendelith")
        self.assertEqual(s.active, set(HOSTILES["S5"]))
        self.assertFalse(s.report(met=True, stone=True, offered=True)["handed"])
        for f in HOSTILES["S5"]:
            s.defeat(f)
        self.assertEqual(s.report()["state"], "pending")
        self.assertEqual(s.report(met=True)["state"], "allied")
        s.roster[NOR].harm(161)
        self.assertEqual(s.report(met=True)["state"], "pending")
        s.roster[NOR].heal(1)
        self.assertTrue(s.report(met=True, stone=True, offered=True)["handed"])
        for friend in (*COURT, *INSIDE):
            s.roster[friend].kill("test")
        self.assertEqual(s.report(met=True)["state"], "pending")
        # Civilians never fill a vacant military seat.
        s.trail_dead = frozenset(("Yaris", "Tilda", "Ezkaar"))
        self.assertEqual(s.report(met=True, locals_safe=6)["state"], "refused")
        t = Station()
        t.roof("entered")
        t.defeat("Garos")
        t.roof("entered")
        self.assertNotIn("Garos", t.active)


class Breach(TestCase):
    def test_exact_attacks_on_objects(self):
        self.assertEqual(sum(w for damage, w in breach.hammer()), 1)
        self.assertEqual(breach.hammer()[0], (0, F(3, 20)))
        self.assertEqual(max(k for k, w in breach.hammer()), 110)
        self.assertEqual(breach.survival(120, 1, "single"), 1)
        self.assertAlmostEqual(float(1 - breach.survival(80, 1, "full")), 0.972348, places=5)
        self.assertAlmostEqual(float(1 - breach.survival(120, 1, "full")), 0.750447, places=5)
        self.assertGreater(breach.survival(80, 1, "physicalOnly"), breach.survival(80, 1, "full"))
        self.assertGreater(breach.survival(80, 1, "hammers"), breach.survival(80, 1, "physicalOnly"))

    def test_no_condition_on_a_door(self):
        d = breach.Barrier(120)
        self.assertEqual(d.blow(Fixed(face=20), 1, 1), 110)
        self.assertEqual(d.hp, 10)
        self.assertEqual(d.blow(Fixed(face=3), 1, 2), 0)
        self.assertEqual(d.shatter(Fixed(face=1), 1), 14)
        self.assertFalse(d.blocked)
        with self.assertRaises(ValueError):
            d.blow(Fixed(), 2, 1)

    def test_passwall_does_not_always_clear_the_obstacle(self):
        args = {
            "visible": True,
            "distance": 30,
            "solid": "stone",
            "thickness": 5,
            "width": 5,
            "height": 8,
            "free": True,
        }
        self.assertTrue(breach.passage(**args)["largeMayPass"])
        for update in (
            {"visible": False},
            {"distance": 35},
            {"solid": "iron"},
            {"thickness": 25},
            {"width": 4},
            {"occupied": True},
            {"free": False},
        ):
            self.assertFalse(breach.passage(**{**args, **update})["largeMayPass"])
        with self.assertRaises(ValueError):
            breach.passage(**{**args, "height": 10})


class Fields(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grids, cls.selection = geometry.build()
        cls.maps, cls.other = pressure.templates()
        cls.regular = cls.grids["square"]["55"]
        cls.tables = {k: tables(v) for k, v in cls.grids["square"].items()}
        ref = Hand(Body(Seat(actor([2] * len(COLUMNS), ()), 30, 2, 1, 2, wis_save=2)), 80, 16, 2, "Ref")
        cls.cards = tuple(
            Kit(Supply(Aid(h)), s, ()) for h, s in zip((ref, *helpers(), ref), (1, 3, 1, 1), strict=True)
        )
        caster = ref._replace(spells=("Counterspell",), slots=(4, 3, 3, 3, 2, 1, 1))
        cls.wand = (Kit(Supply(Aid(caster, counter=5)), 1, ((WALL, 18), (PATTERN, 18))), *cls.cards[1:])

    def test_whole_batch_rule_and_normal_exposure(self):
        self.assertEqual(self.selection, self.other)
        self.assertEqual(self.selection, {"primary": "square", "quarantined": {}})
        for k, g in self.grids.items():
            b = g["60"]["views"]
            self.assertEqual(b[0]["range"][0], 65)
            self.assertEqual(b[8]["range"][0], 60)
            self.assertEqual(b[15]["leaves"], [6] if k == "square" else [])
        changed = deepcopy(self.grids)
        changed["square"]["60"]["views"][0]["range"][0] -= 5
        self.assertEqual(grid_policy.choose(changed, geometry.audit)["primary"], "alternating")
        changed["alternating"]["65"]["views"][15]["leaves"] = [6]
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(changed, geometry.audit)

    def test_only_see_whats_inside_the_opening(self):
        for mode, number in (("square", 5), ("alternating", 4)):
            room = Targets(self.grids[mode]["55"], Siege())
            self.assertEqual(room.burst(31)[1].bit_count(), number)
        narrow = Targets(self.regular, Siege(width=5))
        self.assertIsNone(narrow.burst(31 ^ narrow.visible))
        self.assertEqual(narrow.burst(31), narrow.burst(narrow.visible))
        other = Targets(self.regular, Siege(group="wide"))
        self.assertEqual((other.burst(31)[1] & other.visible).bit_count(), 3)

    def test_shatter_does_not_pass_through_the_same_door(self):
        v = Siege()
        rolls = Fixed({"siege/1/hammer/1/hit": 1, "siege/1/hammer/2/hit": 1})
        battle = Battle(self.regular, v, rolls, Targets(self.regular, v))
        battle.assault()
        self.assertEqual((battle.gate.hp, battle.gate.method), (0, "shatter"))
        self.assertEqual((battle.area_hits, battle.attacks), (0, 0))
        self.assertEqual([p.hp for p in battle.guards], [161, 65, 65, 65, 65])
        battle = Battle(self.regular, v, Fixed(face=20), Targets(self.regular, v))
        battle.assault()
        self.assertEqual((battle.gate.method, battle.attacks, battle.bursts), ("hammer1", 1, 1))
        self.assertGreater(battle.area_hits, 0)
        self.assertTrue(battle.guards[0].prone)

    def test_shared_damage_and_parry(self):
        v = Siege()
        b = Battle(self.regular, v, Fixed(face=8), Targets(self.regular, v))
        b.gate.apply(80, 1, "test")
        b.stone(1)
        self.assertEqual((b.ripostes, b.guards[0].hp), (1, 161))
        b.stone(2)
        self.assertLess(b.guards[0].hp, 161)
        b.shatter(None)
        self.assertEqual([p.hp for p in b.guards[1:]], [9] * 4)

    def test_timing_and_motion(self):
        game = pressure.Office(self.maps["square"], "entered", Fixed(face=12))
        round_(game, (1, 2, 0))
        self.assertEqual(game.position, 0)
        round_(game, (1, 2, 0))
        self.assertEqual(game.position, 31)
        self.assertEqual(game.advanced, 2)
        self.assertEqual(game.cost, 25)
        self.assertFalse(game.policy.cover)
        game = pressure.Office(self.maps["alternating"], "squeeze", Fixed())
        round_(game, (0, 2, 1))
        self.assertFalse(game.gate.blocked)
        round_(game, (0, 2, 1))
        self.assertEqual(game.cost, 30)

    def test_case_does_not_target_by_class(self):
        a = Yard(self.tables["55"], self.cards, Fixed(), Entry())
        b = Yard(self.tables["55"], self.wand, Fixed(), Entry())
        for i in range(8):
            a.pos = b.pos = i
            self.assertEqual(a.target(1, 60, spell=True), b.target(1, 60, spell=True))
            self.assertEqual(a.target(2, 10), b.target(2, 10))
        self.assertEqual(b.target(1, 60, spell=True), 2)
        b.sp.observed = 1
        self.assertEqual(b.target(1, 60, spell=True), 0)
        b.spell_targets.add(0)
        self.assertEqual(b.target(1, 60, spell=True), 2)

    def test_counter_range_and_reaction_refresh(self):
        game = Yard(self.tables["60"], self.wand, Fixed(face=1), Entry(span="60"))
        self.assertFalse(game.sp.stop("x", game.view["range"], 10, siege=True))
        self.assertTrue(game.s.people[0].reaction)
        self.assertTrue(game.sp.stop("a", [60] * 4, 10, siege=True))
        self.assertFalse(game.sp.stop("b", [60] * 4, 10, siege=True))
        self.assertTrue(game.t.begin(0))
        self.assertTrue(game.sp.stop("c", [60] * 4, 9))
        self.assertEqual(game.sp.slots(), 2)
        wait = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry(wait_once=True))
        self.assertFalse(wait.sp.stop("a", [30] * 4, 9))
        self.assertTrue(wait.sp.stop("b", [30] * 4, 9))
        self.assertEqual(wait.sp.slots(), 1)

    def test_counterspell_magic_resistance(self):
        game = Yard(self.tables["55"], self.wand, Fixed({"q/counter/b": 8}, face=1), Entry())
        self.assertFalse(game.sp.stop("q", [60] * 4, 10, siege=True))
        self.assertEqual((game.sp.stone_answers, game.sp.stone_stops, game.sp.slots()), (1, 0, 1))

    def test_no_free_exit_to_counter(self):
        for v in (True, False):
            game = Yard(self.tables["60"], self.wand, Fixed(), Entry(span="60", edge=True, ward=v))
            game.pos = 7
            game.player(0)
            self.assertEqual((game.moved, game.veto, game.disengage), (0, 1, 0) if v else (5, 0, 1))
        game = Yard(self.tables["60"], self.wand, Fixed(), Entry(span="60", edge=True))
        game.grip = 1
        game.player(0)
        self.assertEqual(game.moved, 0)

    def test_counter_and_end_of_concentration(self):
        g = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry())
        g.player(0)
        self.assertEqual(g.sp.ward, WALL)
        self.assertFalse(g.sp.dispel(1, [50] * 4))
        g.sp.wound(0, 6, "blade")
        self.assertEqual((g.sp.ward, g.sp.lost), (None, 1))
        g = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry(dome=False, counter=False))
        g.player(0)
        self.assertEqual(g.sp.ward, PATTERN)
        self.assertTrue(g.sp.dispel(1, [40] * 4))
        self.assertEqual((g.sp.stripped, g.sp.ward), (1, None))
        g = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry(prior="depleted"))
        g.player(0)
        self.assertEqual(g.sp.attempts, 0)

    def test_continuation_pays_and_cannot_restore_the_first_turn(self):
        order = (0, 6, 8, 4, 5, 1, 2, 3, 7)

        def trial(keep):
            g = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry(charged=False), order=order)
            return continuation(g, self.maps["square"], keep=keep)

        hold, drop = trial(True), trial(False)
        self.assertEqual(hold[1], drop[1])
        self.assertEqual(hold[1]["uses"], 1)
        self.assertEqual(hold[1]["interrupted"], 1)
        self.assertEqual(hold[8]["doorHP"], 80)
        self.assertLess(drop[8]["doorHP"], 80)
        late = Yard(self.tables["55"], self.wand, Fixed(face=20), Entry(), order=(6, 0, 4, 5, 1, 2, 3, 7, 8))
        r = late.run()
        self.assertTrue(r["open"] and not r["tried"])
        report.check(r, 1)
        with self.assertRaises(ValueError):
            report.check({**r, "blades": 7}, 1)

    def test_turn_budget_and_senses(self):
        for tag, v in methods().items():
            g = Yard(self.tables[v.span], self.wand, study.tape(372), v)
            x = g.run()
            report.check(x, 1)
            if tag == "blind":
                self.assertEqual(x["tried"] + x["stoppedHall"], 0)
            self.assertEqual(len(g.station.withdrawn), 3)
            self.assertEqual([g.station.roster[k].hp for k in REFUGE], [4] * 6)
            self.assertEqual(g.station.report(met=True)["state"], "pending")

    def test_counterattack_can_prevent_an_unearned_pursuit(self):
        game = pressure.Office(self.maps["square"], "entered", Fixed(face=20))
        round_(game, (1, 2, 0))
        self.assertTrue(game.siege_hp)
        round_(game, (1, 2, 0))
        self.assertEqual((game.siege_hp, game.advanced), (0, 0))

    def test_spells_do_not_receive_half_cover_bonus(self):
        g = Yard(self.tables["55"], self.wand, Fixed(face=1), Entry())
        g.pos = 3
        g.s.people[1].hp = 0
        self.assertTrue(g.view["cover"][5][2])
        self.assertEqual(g.target(1, 60, spell=True), 2)
        g.glabrezu(1)
        self.assertEqual(g.signals[2][:2], (1, False))
        self.assertTrue(g.sp.observed & 1)
        g.glabrezu(2)
        self.assertEqual(g.signals[0][:2], (2, True))

    def test_both_grids_preserve_melee_constraints(self):
        for mode in self.grids:
            field = tables(self.grids[mode]["60"])
            g = Yard(field, self.wand, Fixed(), methods()["step"])
            g.pos = 6
            g.player(0)
            if mode == "square":
                self.assertEqual((g.veto, g.moved), (1, 0))
            else:
                self.assertEqual((g.veto, g.moved), (0, 5))

    def test_seeing_a_cast_and_observing_an_interruption_are_separate(self):
        for cue, expected in (("formation", 2), ("spell", 0), ("impact", 2)):
            g = Read(self.tables["55"], self.wand, Fixed(face=20), Entry(), cue=cue)
            self.assertFalse(g.sp.stop("no", [30] * 4, 9))
            self.assertTrue(g.sp.observed & 1)
            self.assertEqual(g.target(1, 60, spell=True), expected)
            self.assertEqual(g.sp.observed, 1)
        g = Read(self.tables["55"], self.wand, Fixed(face=1), Entry(), cue="impact")
        self.assertTrue(g.sp.stop("yes", [30] * 4, 9))
        self.assertEqual(g.target(1, 60, spell=True), 0)


class Sealed(TestCase):
    def test_sources_and_files(self):
        pins = report.verify()
        self.assertEqual(len(pins["refs"]), 88)
        audit = json.loads((DATA / "audit.json").read_bytes())
        self.assertIs(audit["rankEligible"], False)
        self.assertEqual(audit["sources"], report.sha(report.PINS.read_bytes()))
        for f, h in audit["script"].items():
            self.assertEqual(report.sha((report.HERE / f).read_bytes()), h, f)
        for f, n, h in audit["files"]:
            path = DATA / f
            self.assertEqual(report.sha(path.read_bytes()), h)
            reader = gzip.open if f.endswith("gz") else open
            with reader(path, "rt", encoding="utf-8-sig") as stream:
                self.assertEqual(sum(1 for _ in csv.reader(stream)), n + 1)
        self.assertTrue(set(audit["batches"]["all"]).isdisjoint(audit["batches"]["fresh"]))
        self.assertEqual(audit["placement"], report.digest(geometry.build()[0]))
        self.assertEqual(audit["stances"], report.digest(lines.build()[0]))
        self.assertEqual(len(audit["snapshots"]), 4)

    def test_thresholds_and_grants(self):
        with (DATA / "availability.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 548)
        for r in rows:
            self.assertAlmostEqual(
                float(r["adeptWithWall"]) + float(r["nonAdeptWall"]), float(r["Wall of Force"]), places=5
            )
        for card in ("Cleric", "Druid", "Sorcerer", "Warlock"):
            x = next(r for r in rows if r["identity"] == card)
            self.assertGreater(float(x["adeptWithWall"]), 0)
            self.assertEqual(float(x["nonAdeptWall"]), 0)
        with (DATA / "pressure.csv").open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r["turn"] == "1" and r["plan"] == "entered":
                    self.assertGreater(int(r["open"]), 7700)
                    self.assertEqual(int(r["norDead"]), 0)

    def test_changing_the_clock_is_not_a_reward_for_inattention(self):
        with (DATA / "clock.csv").open(encoding="utf-8-sig") as f:
            data = list(csv.DictReader(f))
        for row in data:
            self.assertEqual(int(row["sharedStart"]) + int(row["clockOnly"]), int(row["startOnDetection"]))
            self.assertEqual(int(row["sharedStart"]), int(row["improved"]) - int(row["worsened"]))
        sample = next(
            r
            for r in data
            if r["identity"] == "Wizard"
            and r["anchor"] == "Ref"
            and r["grid"] == "square"
            and r["turn"] == "5"
            and r["focus"] == "keep"
        )
        self.assertEqual((int(sample["sharedStart"]), int(sample["startOnDetection"])), (107, -927))
        self.assertEqual(sample["directionFlipBoth"], "True")

    def test_denominators_and_directions(self):
        with gzip.open(DATA / "rolls.csv.gz", "rt", encoding="utf-8-sig") as f:
            stats = Counter()
            for row in csv.DictReader(f):
                self.assertEqual(int(row["count"]), study.SIZES[row["study"]])
                stats[row["study"]] += 1
        self.assertEqual(stats["all"], 1096 * 4 * len(study.conditions("all")))
        self.assertEqual(stats["fresh"], 28 * 4 * len(study.conditions("fresh")))
        with (DATA / "directions.csv").open(encoding="utf-8-sig") as f:
            flips = sum(int(x["opposite-up"]) + int(x["opposite-down"]) for x in csv.DictReader(f))
        with gzip.open(DATA / "opposite.csv.gz", "rt", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                self.assertEqual(int(r["own"]) - int(r["substitute"]), int(r["net"]))
                self.assertLess(int(r["own"]) * int(r["net"]), 0)
                flips -= 1
        self.assertEqual(flips, 0)
