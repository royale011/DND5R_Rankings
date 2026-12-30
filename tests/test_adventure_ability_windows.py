import unittest
from collections import Counter, defaultdict
from types import SimpleNamespace

from strength import road_overview
from strength.adventure import ability_outcomes as results
from strength.adventure import ability_review, ability_sources
from strength.adventure import ability_window as contact
from strength.adventure import longsword_control as blade
from strength.adventure.captive_report import data
from strength.adventure.rescue_targets import Casualty


class Piece:
    def __init__(self, hp):
        self.life = Casualty(94, hp, False, character=True)
        self.stock = {"wind": 1, "nine": 0}

    @property
    def hp(self):
        return self.life.hp

    def debit(self, key):
        if self.stock[key] <= 0:
            raise ValueError(key)
        self.stock[key] -= 1

    @staticmethod
    def level(k):
        return 13 if k == "Fighter" else 0


class Host:
    def advantage(self, key, good, bad, faces):
        return good, bad

    def on_hit(self, *args):
        return 0

    def round_turn(self, uid):
        return uid

    def save(self, p, stat, dc, key, **kw):
        self.save_actor = p
        return self.advantage(key, False, False, 20)


class TestAbilityWindow(unittest.TestCase):
    def rules(self, tag, arm):
        class Encounter(contact.Window, Host):
            pass

        e = Encounter()
        e.tag = tag
        e.options = contact.CARDS[tag][2][-1].split("+")
        e.enabled = set(arm.split("+"))
        e.track = defaultdict(list)
        e.seat = e.owner = 2
        e.start = 6
        e.tick = 7
        e.region = "trail"
        e.frame = e.save_actor = None
        e.once = set()
        e.total = lambda _, n, die: n * die
        e.shouted = lambda p: False
        return e

    def test_single_turn_and_target(self):
        g = self.rules("dungeon", "first+hunt")
        p = SimpleNamespace(i=2)
        q = SimpleNamespace(card=None, i="Glaive")

        def hit():
            return g.on_hit(
                p, q, "attack", SimpleNamespace(name="Longbow"), True, 12, 0
            )

        g.frame = (p, q, "attack")
        self.assertEqual(g.advantage("attack/hit", False, True), (True, True))
        self.assertEqual(g.advantage("attack/hit", True, False), (True, False))
        self.assertEqual(g.ledger()["first"]["fired"], 1)
        g.tick += 1
        self.assertEqual(g.advantage("attack/hit"), (False, False))
        self.assertEqual(hit(), 0)
        q.i = "Blazebear"
        self.assertEqual(hit(), 20)
        self.assertEqual(hit(), 0)
        g.owner = "abveku"
        g.once.clear()
        self.assertEqual(hit(), 20)
        self.assertEqual(g.ledger()["hunt"]["otherTurn"], 1)
        self.assertEqual(g.ledger()["hunt"]["spent"], 1)
        p.i = 3
        g.once.clear()
        self.assertEqual(hit(), 0)

    def test_personal_save_and_magic(self):
        p = SimpleNamespace(i=2, rage=0)
        g = self.rules("breaker", "turn")
        self.assertEqual(g.save(p, 4, 18, "shake-dance"), (True, False))
        g.owner = "abveku"
        self.assertEqual(g.save(p, 4, 18, "dance"), (False, False))
        g = self.rules("muscle", "magic")
        self.assertEqual(g.save(p, 2, 19, "spell", magic=True), (False, False))
        p.rage = 5
        self.assertEqual(g.save(p, 4, 18, "dance"), (False, False))
        self.assertEqual(g.save(p, 2, 19, "spell", magic=True), (True, False))
        self.assertFalse(g.check_magic)

    def test_nine_lives_shares_actual_wind(self):
        p = Piece(4)
        ledger = Counter()
        with contact.wind(p, "test", ledger, True, lambda key, d: 5):
            p.life.harm(7)
            self.assertEqual((p.hp, p.life.prone, p.stock["wind"]), (18, False, 0))
            p.life.harm(18)
        self.assertTrue(p.life.dying)
        self.assertEqual(ledger, Counter(seen=2, met=2, spent=1, fired=1, bonus=18))
        self.assertNotIn("harm", vars(p.life))
        p = Piece(4)
        with contact.wind(p, "test", Counter(), True, lambda *a: self.fail()):
            p.life.harm(98)
        self.assertTrue(p.life.dead)
        self.assertEqual(p.stock["wind"], 1)
        p = Piece(1)
        with contact.wind(p, "test", Counter(), False, lambda *a: self.fail()):
            p.life.harm(1)
        self.assertTrue(p.life.dying)
        self.assertEqual(p.stock["wind"], 1)

    def test_sap_timing_and_proficiency(self):
        class Cut(blade.Mastery, Host):
            pass

        g = Cut()
        g.effects = Counter()
        g.slot = g.owner = 1
        g.bonus = True
        g.once = set()
        g.sapped = set()
        who = SimpleNamespace(
            i=1, level=Piece.level, card=SimpleNamespace(school="Viking")
        )
        foe = SimpleNamespace(i="Glaive", card=None)

        def hit():
            return g.on_hit(who, foe, "swing", blade.SWORD, True, 5, 0)

        self.assertEqual(hit(), 5)
        self.assertEqual(hit(), 0)
        g.frame = (foe, who, "return")
        self.assertEqual(g.advantage("return/save"), (False, False))
        self.assertEqual(g.advantage("return/hit"), (False, True))
        self.assertEqual(g.advantage("return/hit"), (False, False))
        g.once.clear()
        g.owner = "Glaive"
        self.assertEqual(hit(), 0)
        g.round_turn(1)
        self.assertFalse(g.sapped)

    def test_false_positive_is_rejected(self):
        with self.assertRaises(ValueError):
            results.room_events(
                "dungeon",
                "hunt",
                "mouth",
                {"first": {}, "hunt": {"seen": 1, "met": 1, "fired": 1, "bonus": 1}},
            )
        with self.assertRaises(ValueError):
            results.validate_event(
                "lives",
                {"fired": 1, "seen": 1, "met": 1, "spent": 1, "bonus": 18},
                True,
            )
        with self.assertRaises(ValueError):
            contact.consolidate({"station": [{"first": 1}, {"first": 2}]})
        with self.assertRaises(ValueError):
            ability_sources.path_of("homebrews/private.json")
        with self.assertRaises(ValueError):
            ability_sources.path_of("5etools-src/../homebrews/private.json")


class TestStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = ability_review.PUBLIC
        cls.rows = ability_review.verify()
        cls.view = road_overview.payload()
        cls.all = [t for t in data(cls.folder / "results.csv") if t["batch"] == "all"]

    def test_population(self):
        self.assertEqual(self.rows["subjects"], 85)
        self.assertEqual(self.rows["nodes"], 462)
        self.assertEqual(len(self.view["windowsBySeat"]), 85)
        self.assertEqual(
            Counter(bool(t["tag"]) for t in self.view["windowsBySeat"].values()),
            {True: 7, False: 78},
        )
        self.assertEqual(
            sum(int(x["visits"]) for x in self.all if x["repeat"] == "8"), 35304
        )
        self.assertEqual(road_overview.render(), road_overview.PAGE.read_bytes())

    def test_sharing_no_activation_and_survivors(self):
        for x in self.all:
            self.assertEqual(x["rankEligible"], "False")
            self.assertEqual(
                int(x["higher"]) + int(x["lowerThanOff"]) + int(x["unchangedAfterUse"]),
                int(x["firedStart"]),
            )
            if x["arm"] == "axe" or x["arm"] == "magic" and x["mission"] != "road":
                self.assertEqual((x["firedStart"], x["delta"]), ("0", "0"))
            if x["mission"] == "road":
                self.assertEqual(
                    int(x["first"]) + int(x["unresolved"]) + int(x["losses"]), 1716
                )
                self.assertEqual(int(x["scale"]), 12 * 572 * int(x["repeat"]))
        cat = next(
            t
            for t in self.all
            if t["arm"] == "lives" and t["grid"] == "square" and t["repeat"] == "8"
        )
        self.assertEqual(
            [
                int(cat[k])
                for k in (
                    "finishPlus",
                    "finishMinus",
                    "lifeOnlyAfterUse",
                    "first",
                    "finish",
                    "delta",
                )
            ],
            [4, 4, 156, 598, 12, 776],
        )

    def test_paid_weapon_and_handoff(self):
        t = self.view["blades"]["square"]
        self.assertEqual(
            {arm: t["road"][arm] for arm in ("short", "long", "mastery")},
            {"short": [501, 120, 12], "long": [481, 110, 5], "mastery": [484, 115, 4]},
        )
        self.assertEqual(
            set(t["road"]),
            {"short", "long", "mastery", "Base", "Active", "safeNet", "change"},
        )
        self.assertEqual(t["same"]["mastery"], [333])
        self.assertEqual(t["fast"]["mastery"], [351])
