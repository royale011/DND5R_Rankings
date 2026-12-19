"""Cross-scene safety evidence, initiative, paid rescue and emergency movement."""

import json
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase

from test_roles import INFO, card, member

from strength.adventure import secure_cases as choices
from strength.adventure import secure_checks as checks
from strength.adventure import secure_day as day
from strength.adventure import secure_extend as extend
from strength.adventure import secure_features as more
from strength.adventure import secure_hold as hold
from strength.adventure import secure_pairs as pairs
from strength.adventure import secure_people as status
from strength.adventure import secure_portal as recall
from strength.adventure import secure_report as report
from strength.adventure import secure_station as extra
from strength.adventure import secure_trials as full
from strength.adventure.fort_units import G
from strength.adventure.live_pilot import sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.roles_loadout import Member
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/secure-20261219"


class Outcomes(TestCase):
    def test_positive_hp_and_stable_both_need_evidence(self):
        crew = [Casualty(10, 10, True) for _ in range(4)]
        for i in (1, 2):
            crew[i].harm(10)
        crew[1].stabilize()
        crew[3].kill("confirmed")
        self.assertEqual(status.Status.observe(crew, 0).labels(), "???D")
        self.assertEqual(status.Status.observe(crew, 15).labels(), "SS?D")
        self.assertEqual(status.Status.observe(crew, 15, unsafe=2).labels(), "S??D")

    def test_actual_return_not_possibility(self):
        old = status.Status(15, 0, 0)
        later = old.replace(status.Status(8, 2, 4))
        self.assertEqual(old.labels(), "SSSS")
        self.assertEqual(later.labels(), "SD?S")
        revived = later.replace(status.Status(2, 0, 0))
        self.assertEqual(revived.labels(), "SS?S")
        with self.assertRaises(ValueError):
            later.replace(status.Status(16, 0, 0))
        with self.assertRaises(ValueError):
            status.Status(1, 1, 0)
        with self.assertRaises(ValueError):
            status.Status.reconcile(15, 16, 0)
        with self.assertRaises(ValueError):
            status.Status(3, 0, 0).check(15)

    def test_unknown_matched_bounds(self):
        left = status.Status(3, 4, 8)
        right = status.Status(1, 2, 12)
        g = pairs.groups()
        pairs.add(g, left, right, 1)
        v = pairs.results(g["party"])
        self.assertEqual((v["safe"], v["net"], v["SD"], v["SU"]), (2, 1, 1, 0))
        self.assertEqual((float(v["netPP"]), float(v["floorPP"]), float(v["ceilingPP"])), (25, -25, 50))
        self.assertEqual(pairs.results(g["self"])["net"], 1)
        self.assertEqual(pairs.results(g["others"])["net"], 0)
        self.assertEqual(pairs.results(g["together"])["dead"], 1)
        self.assertEqual(pairs.four(status.Status(7, 0, 8)).open, 1)
        self.assertEqual(pairs.four(status.Status(15, 0, 0)).safe, 1)

    def test_given_order_is_not_a_confirmed_retreat(self):
        person = SimpleNamespace(i=4, life=Casualty(30, 1, True), burn=0, active=False)
        f = SimpleNamespace(escorts=[person], patrol={4: "Yaris"}, finished="offsite")
        initial = status.Status(7, 0, 0)
        self.assertEqual(day.patrol(None, f, initial).open, 1)
        f.finished = "cleared"
        self.assertEqual(day.patrol(None, f, initial).safe, 7)
        person.life.kill("harm")
        self.assertEqual(day.patrol(None, f, initial).dead, 1)
        self.assertEqual(initial.safe, 7)

    def test_only_actual_losses_can_resume(self):
        with self.assertRaises(ValueError):
            extra.continue_from_loss(SimpleNamespace(finished="cleared"))
        b = bytearray(len(day.FIELDS))
        b[day.FIELDS.index("stop")] = extend.LOSS
        with self.assertRaises(ValueError):
            extend.restored({"q": bytes(b)}, 1, (1, 0, []))
        with self.assertRaises(ValueError):
            extend.restored({"q": bytes(b)}, 1, (2, 1, [(0, "00", 0)]))

    def test_codes_require_the_corresponding_schema(self):
        with self.assertRaises(ValueError):
            pairs.facts("SDUA", {"S": "S", "D": "D", "U": "U"})
        with self.assertRaises(ValueError):
            pairs.facts("SSS", {"S": "S"})
        with self.assertRaises(ValueError):
            pairs.add(pairs.groups(), status.Status(7, 0, 0), status.Status(7, 0, 0), 0)


class Powers(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, _ = full.t.trials.day.fields()

    def battle(self, name, form):
        crew = [member(name, form), member("Bard", i=1), member("Cleric", i=2), member("Monk", i=3)]
        g = more.Trail(tuple(p.card for p in crew), 182, "square", self.maps["square"])
        for j, p in enumerate(crew):
            p.pos = g.team[j].pos
        g.party[:4] = crew
        g.team = crew
        g.rolls()
        g.tick = 1
        g.owner = 0
        g.turn_start(crew[0])
        return g, crew[0], g.enemy[G[0]]

    def test_printing_must_match(self):
        h = card("Barbarian", "Storm Herald")
        self.assertEqual(more.prepared("Barbarian/Path of the Storm Herald/XGE", h), "Storm Herald")
        with self.assertRaises(ValueError):
            more.prepared("Barbarian/Path of the Beast/TCE", h)
        self.assertNotIn("Barbarian/Path of the Storm Herald/XUA2025SubclassesUpdate", more.PACKAGES)

    def test_mastery_only_when_reduced_to_zero(self):
        g, p, _ = self.battle("Monk", "Long Death")
        p.life.hp = 5
        p.temp = 4
        g.damage(p, 8, "s", "force")
        self.assertEqual((p.stock["focus"], p.hp), (13, 1))
        g.damage(p, 1, "s", "force")
        self.assertEqual((p.stock["focus"], p.hp), (12, 1))
        p.stock["focus"] = 0
        g.damage(p, 3, "s", "force")
        self.assertTrue(p.life.dying)

    def test_no_free_reach_or_double_activation(self):
        g, p, _ = self.battle("Monk", "Elements")
        self.assertTrue(g.elements(p))
        self.assertEqual(p.stock["focus"], 12)
        g.turn_start(p)
        self.assertEqual(p.stock["focus"], 12)
        g.disable(p, ("word", G[0], 13))
        self.assertFalse(g.elements(p))
        p.stun = None
        g.turn_start(p)
        self.assertEqual(p.stock["focus"], 11)
        g.tick += 100
        self.assertFalse(g.elements(p))

    def test_agile_parry_expires(self):
        g, p, q = self.battle("Monk", "Kensei")
        p.stock["ammo"] = 1
        start = p.ac
        g.roll = lambda *a: 1
        q.pos = (p.pos[0], p.pos[1] + 1)
        tool = p.card.close._replace(name="Unarmed")
        for j in range(2):
            g.weapon(p, q, tool, f"attack/{j}")
        self.assertEqual(p.ac, start + 2)
        g.turn_start(p)
        self.assertEqual(p.ac, start)

    def test_channel_used_without_reading_ac(self):
        g, p, q = self.battle("Paladin", "Conquest")
        for j, success in enumerate([True, False]):
            self.assertEqual(g.contest(p, q, str(j), p.card.close, 8, 20, 12, success), 22)
        self.assertEqual(p.stock["channel"], 1)
        self.assertEqual(g.contest(p, q, "one", p.card.close, 1, 20, 5, False), 5)

    def test_homing_miss_retain_die(self):
        g, p, q = self.battle("Rogue", "Soulknife")
        g.roll = lambda *a: 3
        tool = p.card.close._replace(name="Psychic Blade")
        p.homing = False
        self.assertEqual(g.contest(p, q, "one", tool, 1, 20, 11, False), 11)
        self.assertFalse(p.homing)
        for hit in (False, True):
            g.contest(p, q, "blade", tool, 9, 20, 18, False)
            g.resolved(p, q, "blade", tool, 9, hit)
            self.assertEqual(p.stock["soul"], 10 - int(hit))

    def test_bonus_and_number_of_replacement_strikes(self):
        self.assertEqual(day.NORMAL, "flurry")
        self.assertTrue(all(t.variant == "flurry" for t in extra.actors()))

    def test_temp_hp_tundra_not_cumulative(self):
        g, p, _ = self.battle("Barbarian", "Storm Herald")
        p.temp = 7
        g.tundra(p)
        g.tundra(p)
        self.assertEqual(p.temp, 7)
        self.assertEqual(g.team[1].temp, 4)


class Transit(TestCase):
    def test_known_destination_and_mishap_chain(self):
        class Dice:
            def __init__(self):
                self.rolls = iter((17, 43, 60, 4))

            def number(self, key, n):
                return next(self.rolls)

            def dice(self, key, count, sides):
                return count

        self.assertEqual(recall.resolve(Dice(), "once"), ("off", [3, 3], 2, 4))
        self.assertEqual(recall.resolve(Dice(), "linked"), ("home", [], 0, 0))

    def test_reader_is_assigned_before_travel(self):
        crew = [member("Monk"), member("Wizard"), member("Bard")]
        crew[1].available.add(recall.TELEPORT)
        self.assertEqual(recall.reader(crew), 2)
        self.assertIsNone(recall.reader([member("Cleric"), member("Fighter")]))

    def test_reserve_can_still_pay_to_leave(self):
        h = card("Wizard", spells=("Teleport", "Fireball"), slots=(0, 0, 1, 0, 0, 0, 1))
        q = choices.Reserve(0, (0, 0), h, INFO, "")
        self.assertEqual(q.pay("Fireball", 3, up=True), 3)
        self.assertEqual(q.pay("Teleport", 7), 0)
        q.spent = False
        self.assertFalse(q.slot(3))
        self.assertEqual(q.pay("Teleport", 7), 7)
        q.check()

    def test_reprice_after_opportunity_attack(self):
        caster = Member(
            0, (0, 0), card("Wizard", spells=("Shield", "Teleport"), slots=(1, 0, 0, 0, 0, 0, 1)), INFO, ""
        )
        crew = [caster, member("Fighter", i=1), member("Monk", i=2)]
        for p in crew[1:]:
            p.life.hp = 0
        f = object.__new__(recall.Retreat)
        f.plan = recall.PLANS["both"]
        f.party = crew
        f.committed_trip = False
        f.owner_scroll = 0
        f.logbook = Counter()
        f.live = lambda: [SimpleNamespace(awake=True)]
        f.sight_at = lambda *a: True
        f.sight = lambda *a: True
        f.location = lambda *a: (((0, 0), (0, 1)), 5, 0)
        f.walk = lambda p, route: p.pay("Shield", 1)
        self.assertEqual(f.proposal(caster)[0], "scroll")
        self.assertEqual(f.logbook["switched"], 1)
        self.assertEqual(caster.slots[-1], 1)
        f.owner_scroll = None
        self.assertIsNone(f.option(caster))

    def test_prearranged_consent_and_no_unowned_exit(self):
        people = [member("Bard"), member("Druid"), member("Monk"), member("Wizard")]
        people[2].life.hp = 0
        self.assertTrue(recall.trigger(recall.PLANS["first"], people))
        self.assertFalse(recall.trigger(recall.PLANS["both"], people))
        people[3].life.hp = 0
        self.assertTrue(recall.trigger(recall.PLANS["both"], people))
        self.assertFalse(recall.trigger(recall.PLANS["last"], people))

    def test_no_confirmed_arrival_on_failed_teleport(self):
        r = Counter(attempt=1, spentScroll=1, carrierTravels=1, issued=1, active=1, off=1)
        _, end = checks.checked([r[k] for k in choices.COLUMNS])
        self.assertEqual(end.open, 15)
        r["joined"] = 1
        with self.assertRaises(ValueError):
            checks.checked([r[k] for k in choices.COLUMNS])

    def test_wounded_party_looks_for_actual_help(self):
        game = SimpleNamespace(sight_at=lambda *a: True, sight=lambda *a: True)
        group = [
            member("Bard", i=0),
            member("Monk", "Mercy", i=1),
            member("Fighter", i=2),
            member("Rogue", i=3),
        ]
        group[2].life.hp = 0
        self.assertFalse(hold.watch(game, group[0], group))
        group[3].life.hp = 3
        self.assertFalse(hold.watch(game, group[0], group))
        group[1].stock["focus"] = 0
        self.assertTrue(hold.watch(game, group[0], group))
        group[1].stock["focus"] = 3
        group[3].life.hp = 0
        self.assertTrue(hold.watch(game, group[0], group))
        game.sight_at = lambda *a: False
        self.assertFalse(hold.watch(game, group[0], group))


class Published(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DATA / "audit.json").read_bytes())

    def read(self, name):
        import csv
        import gzip

        with (gzip.open if name.endswith("gz") else open)(DATA / name, "rt", encoding="utf-8-sig") as fp:
            yield from csv.DictReader(fp)

    def test_evidence(self):
        self.assertFalse(self.audit["eligible"])
        self.assertGreaterEqual(len(report.verify()["objects"]), 70)
        self.assertEqual(self.audit["normal"], "flurry")
        self.assertEqual(self.audit["whole"], 548 * 572 * 2)
        self.assertEqual(self.audit["sources"], sha(report.PINS.read_bytes()))
        self.assertEqual(self.audit["selection"], full.t.trials.day.fields()[1])
        for name, count, h in self.audit["files"]:
            self.assertEqual(sha((DATA / name).read_bytes()), h)
            self.assertEqual(sum(1 for _ in self.read(name)), count)
        for script, h in self.audit["scripts"].items():
            self.assertEqual(sha((report.HERE / script).read_bytes()), h)

    def test_unmoved_and_repeated_seats(self):
        for v in self.read("routes.csv.gz"):
            self.assertEqual(int(v["n"]), 572)
            self.assertEqual(int(v["earlierJoined"]), int(v["continuationJoined"]))
            self.assertEqual(
                sum(int(v[x + "Safe"]) for x in ("went", "held", "stopped")), int(v["finalSafe"])
            )
            for step in ("first", "final"):
                self.assertEqual(sum(int(v[step + k]) for k in ("Safe", "Dead", "Open")), 2288)
                self.assertEqual(int(v[step + "Net"]), int(v[step + "SelfNet"]) + int(v[step + "OthersNet"]))
                self.assertLessEqual(float(v[step + "LowPP"]), float(v[step + "NetPP"]))
                self.assertGreaterEqual(float(v[step + "HighPP"]), float(v[step + "NetPP"]))
            self.assertEqual(
                int(v["firstSafe"]), int(v["finalSafe"]) + int(v["lostLater"]) + int(v["uncertainLater"])
            )
            self.assertEqual(int(v["eligible"]), 0)

    def test_coverage_is_not_a_grade(self):
        actors = list(self.read("coverage.csv"))
        self.assertEqual(
            Counter(v["role"] for v in actors), {"base": 28, "subclass": 509, "build": 10, "replacement": 1}
        )
        self.assertEqual({v["identity"] for v in actors if v["clause"]}, set(more.PACKAGES))
        self.assertEqual(sum(int(v["size"]) > 1 for v in actors), 120)
        self.assertEqual(self.audit["equivalentInputs"], 450)

    def test_monk_debits(self):
        for r in self.read("focus.csv"):
            self.assertEqual(int(r["n"]), 286)
            left = sum(int(r[t]) for t in ("roadExp", "stationExp", "left"))
            right = sum(int(r[t]) for t in ("prayer", "metabolism")) + 286 * 13
            self.assertEqual(left, right)
            self.assertLessEqual(int(r["roadSave"]), int(r["roadExp"]))
            self.assertLessEqual(int(r["stationSave"]), int(r["stationExp"]))

    def test_independent_contacts(self):
        samples = {*full.t.HOLD, *hold.FRESH}
        groups = Counter()
        for r in self.read("travel.csv.gz"):
            self.assertIn(int(r["batch"]), samples)
            self.assertEqual(int(r["cases"]), 286)
            self.assertEqual(sum(int(r[t]) for t in ("peopleSafe", "peopleDead", "pending")), 1144)
            self.assertEqual(
                sum(int(r[t]) for t in ("spentScroll", "slot", "interrupted")), int(r["attempt"])
            )
            self.assertEqual(int(r["ownNet"]) + int(r["otherNet"]), int(r["safeNet"]))
            groups[r["identity"], r["mode"], int(r["batch"])] += 1
        for n in samples:
            for key in choices.CANDIDATES:
                for mode in ("square", "alternating"):
                    self.assertEqual(
                        groups[key, mode, n], len(hold.PLANS if n in hold.FRESH else recall.PLANS)
                    )

    def test_identical_deaths_do_not_hide_different_exposure(self):
        for d in self.read("overlap.csv"):
            self.assertEqual(int(d["gain"]), int(d["gainedFromPending"]) + int(d["gainedFromDead"]))
            self.assertLessEqual(int(d["traded"]), int(d["beforeOnly"]))
        for row in self.read("previous.csv"):
            self.assertEqual(int(row["safe"]) + int(row["dead"]) + int(row["pending"]), int(row["people"]))
            self.assertEqual(int(row["more"]) - int(row["fewer"]), int(row["net"]))

    def test_replayed_exceptions(self):
        filename = DATA / "casts.json"
        events = json.loads(filename.read_bytes())
        self.assertEqual(self.audit["casts"], [len(events), sha(filename.read_bytes())])
        record = next(r for r in events if r["case"] == "shield")
        self.assertEqual(record["seed"], 8592110112)
        self.assertEqual(record["keepBoth"]["travel"]["spentScroll"], 1)
        self.assertEqual(record["keepBoth"]["travel"]["slot"], 0)
        changed = [q for q in events if q["case"] == "square-change"]
        self.assertTrue(any(x["both"]["travel"].get("interrupted") for x in changed))
        for x in changed:
            self.assertNotEqual(x["both"]["joined"], x["stay"]["joined"])
