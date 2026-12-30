import unittest
from collections import defaultdict
from types import SimpleNamespace as Obj

from strength import road_overview
from strength.adventure import (
    protector_results,
    protectors,
    rogue_results,
    skirmish,
    skirmish_report,
)
from strength.adventure.captive_report import data


class Host:
    frame = None
    save_actor = None
    seat = owner = 0
    site = "trail"

    def __init__(self):
        self.witness = defaultdict(list)
        self.party = [
            Obj(i=0, awake=True, rage=True, react=True, hp=60, sneak=False),
            Obj(i=1, awake=True, life=Obj(maximum=40), rage=False, hp=25),
        ]
        self.target = Obj(i="away", card=None, react=True)
        self.visible = True

    def damage(self, p, harm, *a, **kw):
        return harm

    def sight(self, p, q, d):
        return self.visible and d == 30

    def total(self, key, n, faces):
        return n * faces

    def advantage(self, key, good, bad, faces):
        return good, bad

    def opportunity(self, p, q):
        p.react = False

    def present(self):
        return [*self.party, self.target]

    def dist(self, p, q):
        return 10 if p.i == 1 else 5

    def on_hit(self, *a):
        return 0

    def turn_start(self, p):
        p.life.prone = False
        p.move = p.pace // 2


class Probe(protectors.Features, Host):
    code = "guardian"
    rule_name = "defend"


class Operations(unittest.TestCase):
    def test_reaction_is_shared(self):
        g = Probe()
        p, q = g.party
        self.assertEqual(g.damage(p, 23, "attack", "force"), 23)
        g.visible = False
        self.assertEqual(g.damage(q, 23, "attack", "force"), 23)
        self.assertTrue(p.react)
        g.visible = True
        self.assertEqual(g.damage(q, 23, "attack", "force"), 5)
        self.assertFalse(p.react)
        self.assertEqual(g.damage(q, 23, "attack", "force"), 23)
        self.assertEqual(g.handles()["paid"], 1)

    def test_use_observed_health_only(self):
        g = Probe()
        _p, q = g.party
        g.rule_name = "wait"
        self.assertEqual(g.damage(q, 60, "attack", "fire"), 60)
        q.hp = 20
        self.assertEqual(g.damage(q, 4, "attack", "fire"), 0)
        self.assertEqual(g.handles()["removed"], 4)

    def test_distraction_affects_only_other_targets(self):
        g = Probe()
        p, q = g.party
        g.handles()
        g.on_hit(p, g.target, "attack", True, False, 10, 0)
        g.frame = g.target, q, "test", None, False
        self.assertEqual(g.advantage("test/hit"), (False, True))
        g.frame = g.target, p, "test", None, False
        self.assertEqual(g.advantage("test/hit"), (False, False))
        p.life = Obj(prone=False)
        p.pace = 30
        g.turn_start(p)
        self.assertFalse(g.spectres)

    def test_attack_roll_not_hit_is_enough_for_that_opponent_only(self):
        g = Probe()
        g.code, g.rule_name = "swash", "both"
        p = g.party[0]
        g.frame = p, g.target, "test", Obj(limit=5), False
        g.advantage("test/hit")
        g.opportunity(g.target, p)
        self.assertTrue(g.target.react)
        other = Obj(i="else", react=True)
        g.opportunity(other, p)
        self.assertFalse(other.react)
        g.owner = "later"
        g.opportunity(g.target, p)
        self.assertFalse(g.target.react)

    def test_sneak_cannot_stack_or_ignore_disadvantage(self):
        g = Probe()
        g.code, g.rule_name = "swash", "both"
        p = g.party[0]
        sword = Obj(limit=5, name="Shortsword")
        g.frame = p, g.target, "test", sword, False

        def hit():
            return g.on_hit(p, g.target, "test", sword, True, 7, 0)

        g.advantage("test/hit", False, True)
        self.assertEqual(hit(), 0)
        g.advantage("test/hit", True, True)
        self.assertEqual(hit(), 84)
        self.assertEqual(hit(), 0)
        p.sneak = False
        g.dist = lambda a, b: 5
        g.advantage("test/hit")
        self.assertEqual(hit(), 0)

    def test_rise_only_after_prone(self):
        g = Probe()
        g.code, g.rule_name = "brew", "stand"
        p = g.party[0]
        p.life = Obj(prone=True)
        p.pace, p.can_move = 50, True
        g.turn_start(p)
        self.assertEqual((p.move, g.handles()["feet"]), (45, 20))
        g.turn_start(p)
        self.assertEqual(g.handles()["stand"], 1)

    def test_inadmissible(self):
        with self.assertRaises(ValueError):
            protector_results.condition("guardian", "wait", {"paid": 1, "met": 1})
        with self.assertRaises(ValueError):
            skirmish_report.clean("parent", {"slip": 1, "engage": 1, "dash": 1})
        with self.assertRaises(ValueError):
            skirmish_report.clean(
                "both",
                {
                    "contact": 1,
                    "qualified": 1,
                    "alone": 1,
                    "blade": 1,
                    "hit": 1,
                    "duel": 1,
                    "plain": 1,
                },
            )
        with self.assertRaises(ValueError):
            skirmish_report.clean("both", {"opportunity": 1})

    def test_partial_budget_and_blocked_corners(self):
        p = Obj(
            pos=(0, 0),
            busy=False,
            can_move=True,
            size=1,
            life=Obj(prone=False),
            pace=30,
            move=5,
            bonus=True,
            parity=0,
        )
        q = Obj(pos=(1, 0), size=1, reach=5, tiles=((1, 0),))
        g = Obj(
            mode="square",
            present=lambda: [p, q],
            sight=lambda *a: True,
            sight_at=lambda *a: True,
            civilians=[],
            floor=frozenset((x, 0) for x in range(-3, 2)),
        )
        self.assertEqual(skirmish.plan(g, p, q, True)[1], 5)
        self.assertEqual(skirmish.plan(g, p, q, True, dash=True)[1], 10)
        g.risk_tiles = {(-1, 0)}
        self.assertIsNone(skirmish.plan(g, p, q, True, dash=True))
        g.risk_tiles = set()
        g.floor = frozenset(((0, 0), (1, 0), (-1, 1)))
        self.assertIsNone(skirmish.plan(g, p, q, True, dash=True))


class Reports(unittest.TestCase):
    def test_receipts(self):
        self.assertEqual(protector_results.verify(), 316)
        self.assertEqual(skirmish_report.verify(), 168)
        self.assertEqual(rogue_results.verify(), 108)
        for folder, table in (
            (protector_results.PUBLIC, "outcomes"),
            (skirmish_report.PUBLIC, "tactics"),
        ):
            for row in data(folder / (table + ".csv")):
                self.assertLessEqual(int(row["friendsCrossed"]), int(row["friends"]))
                self.assertLessEqual(int(row["selfCrossed"]), int(row["selfSafe"]))
                if row["task"] != "road":
                    self.assertGreaterEqual(
                        int(row["selfCrossed"]) + int(row["friendsCrossed"]),
                        int(row["finish"]),
                    )
                self.assertEqual(row["rankEligible"], "False")

    def test_controls_are_not_more_routes(self):
        view = road_overview.payload()
        self.assertEqual(
            len([1 for p in view["windowsBySeat"].values() if not p["tag"]])
            - len(view["added"]),
            75,
        )
        q = view["rogueTactics"]["square"]
        self.assertEqual(
            [
                [q[k][who]["same"]["finish"] for who in ("rogue", "swash")]
                for k in ("aim", "step", "pressure")
            ],
            [[276, 276], [260, 268], [279, 279]],
        )
        seedSets = rogue_results.trial.draws()
        self.assertEqual(len({c[0] for c in seedSets}), 572)
        self.assertFalse(
            {c[0] for c in seedSets}
            & {c[0] for c in rogue_results.trial.previous.pilot.draws()}
        )
