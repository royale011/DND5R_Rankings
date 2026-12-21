"""A cautious route must be payable by this actor before the downstream outcome is known."""

import json
import unittest
from collections import Counter
from types import SimpleNamespace as NS

from strength import lane_view
from strength.adventure import grid_policy as grid
from strength.adventure import (
    lane_area,
    lane_compare,
    lane_directions,
    lane_edition,
    lane_high_report,
    lane_obstacle,
    lane_results,
    lane_trio_report,
    lane_trios,
)
from strength.adventure import lane_position as move
from strength.adventure.fort_field import Field
from strength.adventure.fort_map import between
from strength.adventure.fort_orders import Evidence
from strength.adventure.validation import digest


class Walker:
    def __init__(self, i, p, friend=True):
        self.i, self.pos, self.card = i, p, friend
        self.awake = self.can_move = self.react = self.active = True
        self.vanish = None
        self.life = NS(prone=False, dead=False)
        self.move = self.speed = self.pace = 30
        self.size = 1
        self.reach = 5
        self.parity = 0
        self.hp = 10
        self.pinned = False
        self.stun = None

    @property
    def tiles(self):
        return (self.pos,)

    def check(self):
        pass


def board(*party):
    foes = []
    g = NS(
        party=list(party),
        force=None,
        mode="square",
        civilians=[],
        tick=5,
        start=3,
        owner=0,
        sign={"guard": Evidence()},
        rule=NS(threat="consequence"),
        floor=frozenset((i, j) for i in range(1, 8) for j in range(41, 48)),
        path_limit=90,
    )
    g.present = lambda: [*party, *foes]
    g.live = lambda: foes
    g.sight = lambda a, b, r=500: g.dist(a, b) <= r
    g.sight_at = lambda *args: True
    g.cover = lambda *args: False
    g.dist = lambda a, b: between(g.mode, a.pos, a.size, b.pos, b.size)
    g.note = lambda *args: None
    g.entry_effects = lambda *args: None
    g.opportunity = lambda u, p: setattr(u, "react", False)
    return g


class Tactics(unittest.TestCase):
    def test_ties_keep_relevant_evidence_but_do_not_prefer_the_east_or_first_seat(self):
        a, b = Walker(0, (2, 41)), Walker(1, (4, 41))
        g = board(a, b)
        guard = Walker("guard", (3, 41), False)

        def chosen(seed):
            return move.targets(seed, Counter(), "fort")(g, guard)

        v = chosen(123)
        g.party.reverse()
        a.pos, b.pos = b.pos, a.pos
        self.assertIs(v, chosen(123))
        self.assertEqual({chosen(i) for i in range(32)}, {a, b})
        g.sign["guard"].notice(b.i, g.tick, "hurt")
        self.assertIs(chosen(123), b)
        g.sight = lambda p, q, r=100: q is a
        self.assertIs(chosen(123), a)

    def test_never_skip_a_paid_prefix_or_teleport_an_interrupted_walker(self):
        p, f = Walker(0, (1, 42)), Walker(1, (2, 42))
        g = board(p, f)
        guard = Walker("guard", (1, 43), False)
        g.live().append(guard)
        log = []

        def interrupt(u, h):
            log.append(h.pos)
            h.can_move = False
            u.react = False

        g.opportunity = interrupt
        path = ((p.pos, f.pos, (3, 42)), 10, 0)
        counts = Counter()
        self.assertFalse(move.walking(counts)(g, p, path))
        self.assertEqual((log, p.pos, p.move, counts["sharedStop"]), ([f.pos], f.pos, 25, 1))
        move.audit(g)
        self.assertEqual(counts["partialFeet"], 5)
        p.pos = (4, 43)
        move.audit(g)
        p.pos = f.pos
        with self.assertRaises(ValueError):
            move.audit(g)

    def test_prone_and_diagonal_carry(self):
        p = Walker(0, (1, 42))
        g = board(p)
        g.mode = "alternating"
        p.life.prone = True
        stats = Counter()
        for dest, fee in (((2, 43), 5), ((3, 44), 10)):
            self.assertTrue(move.walking(stats)(g, p, ((p.pos, dest), fee, 0)))
        self.assertEqual((p.parity, p.move, stats["stood"], stats["feet"]), (0, 0, 1, 15))
        self.assertFalse(move.walking(stats)(g, p, ((p.pos, (4, 44)), 5, 0)))

    def test_pack_tactics_precedes_coordinates_and_precedes_a_tie(self):
        a, b = Walker(0, (2, 41)), Walker(1, (4, 41))
        g = board(a, b)
        attacker = Walker("guard", (3, 41), False)
        mate = Walker("ally", (1, 41), False)
        g.live().extend([mate, attacker])
        stats = Counter()
        assert a.pos < b.pos
        self.assertIs(move.targets(1, stats, "giant", True)(g, attacker), a)
        self.assertEqual(stats["packFirst"], 1)
        self.assertIs(move.targets(99, stats, "giant")(g, attacker), a)
        self.assertEqual(stats["fortTies"], 0)
        mate.awake = False
        self.assertIs(move.targets(1, stats, "giant", True)(g, attacker), b)
        self.assertEqual(stats["packFirst"], 1)

    def test_gaze_prefers_closer_pair_even_if_visible_order_changes(self):
        a, b, c, h = Walker(0, (1, 41)), Walker(1, (3, 42)), Walker(2, (3, 44)), Walker(3, (5, 43))
        g = board(a, b, c, h)
        bear = Walker("guard", (3, 43), False)
        bear.ready = True
        g.site = "den"
        self.assertEqual(lane_area.watch(1, g, bear, Counter()), [b, c])
        h.pos = (4, 43)
        seen = Counter()
        victims = lane_area.watch(7, g, bear, seen)
        self.assertEqual(seen["gazeTies"], 1)
        g.party.reverse()
        self.assertEqual(victims, lane_area.watch(7, g, bear, seen))
        self.assertNotIn(a, victims)

    def test_end_only_off_occupied_ground(self):
        p, f = Walker(0, (1, 42)), Walker(1, (2, 42))
        p.move = 5
        g = board(p, f)
        self.assertFalse(move.walking(Counter())(g, p, ((p.pos, f.pos, (3, 42)), 10, 0)))
        self.assertEqual((p.move, p.pos), (5, (1, 42)))
        self.assertEqual(move.charge(g, p, (p.pos, f.pos), 0, set()), (5, 0))
        self.assertEqual(move.charge(g, p, (p.pos, f.pos), 0, {f.pos}), (10, 0))

    def test_leave_the_only_melee_landing_to_an_ally(self):
        a, b = Walker(0, (3, 42)), Walker(1, (3, 44))
        t = Walker("guard", (5, 42), False)
        g = board(a, b)
        g.live().append(t)
        self.assertEqual(move.reserve(g, a, t, {t.pos, b.pos}, {t.pos}), {(4, 43): 1})
        g.sight = lambda *args: False
        self.assertFalse(move.reserve(g, a, t, {t.pos, b.pos}, {t.pos}))

    def test_no_leaking_hooks(self):
        old = Field.walk
        with self.assertRaises(RuntimeError), move.policy("space", 1, Counter()):
            self.assertIsNot(Field.walk, old)
            raise RuntimeError("interrupt")
        self.assertIs(Field.walk, old)

    def test_ruler_fallback_requires_a_geometry_conflict(self):
        pair = {
            m: {
                (1, 1): {
                    "events": [
                        {
                            "kind": "path",
                            "old": [0, 0],
                            "phase": 0,
                            "steps": [5, 10 if m == "alternating" else 5],
                            "path": [[5, 5], [10, 10]],
                            "spent": 15 if m == "alternating" else 10,
                            "budget": 15,
                        }
                    ]
                }
            }
            for m in grid.MODES
        }
        self.assertEqual(grid.choose(pair, lane_compare.route)["primary"], "square")
        pair["square"][1, 1]["events"][0]["budget"] = 5
        self.assertEqual(grid.choose(pair, lane_compare.route)["primary"], "alternating")
        pair["alternating"][1, 1]["events"][0]["budget"] = 5
        with self.assertRaises(grid.RangeConflict):
            grid.choose(pair, lane_compare.route)

    def test_movement_evidence(self):
        self.assertEqual(
            lane_edition.sources(), json.loads((lane_edition.HERE / "lane_sources.json").read_text())
        )
        self.assertEqual(len(lane_trios.choice_people.cases("fresh")), 572)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = lane_results.PUBLIC
        cls.main = lane_results.public()

    def test_verified_packages(self):
        self.assertEqual(self.main["samples"], 14592)
        for module in (lane_compare, lane_high_report, lane_trio_report, lane_obstacle):
            self.assertFalse(module.public()["rankEligible"])

    def test_joint_direction_and_page(self):
        report = lane_directions.public()
        self.assertEqual(report["primary"], self.main["primary"])
        self.assertEqual(lane_view.render(), lane_view.PAGE.read_bytes())

    def test_rebuild_trios(self):
        details = lane_results.initial.old.read(self.output / "trios.csv.gz")
        raw = []
        for n in range(0, len(details), 48):
            group = details[n : n + 48]
            seed = int(group[0]["seed"])
            seq = []
            for r in group:
                self.assertEqual(int(r["seed"]), seed)
                seq.append(
                    [
                        r["role"],
                        r["day"],
                        r["grid"],
                        r["arm"],
                        [int(r[k]) for k in lane_trios.METRICS],
                        [int(r[k]) for k in lane_trios.OBSERVED],
                    ]
                )
            raw.append([seed, seq])
        self.assertEqual(digest(raw), lane_trio_report.public()["jobs"])
        # Removing coordinate preference can expose Pack Tactics even
        # when no tie roll is needed. Reproduce the independent contrast.
        explained = Counter()
        for _seed, records in raw:
            by_plan = {
                (role, grid, arm): (values, flags)
                for role, day, grid, arm, values, flags in records
                if day == "colossus"
            }
            for role in lane_trios.ROLES:
                for mode in lane_trios.MODES:
                    observed, flags = by_plan[role, mode, "neutral"]
                    if any(flags[:4]) or observed == by_plan[role, mode, "debit"][0]:
                        continue
                    assist, witness = by_plan[role, mode, "assist"]
                    self.assertEqual(observed, assist)
                    self.assertGreater(witness[lane_trios.OBSERVED.index("packFirst")], 0)
                    explained[mode, role] += 1
        self.assertEqual(
            explained,
            {
                ("square", "Wizard"): 34,
                ("square", "Ref"): 34,
                ("alternating", "Wizard"): 49,
                ("alternating", "Ref"): 42,
            },
        )
        totals, net, changes = lane_trio_report.summary(list(lane_trio_report.rows(raw)))
        for key, rows in (("teams", totals), ("margins", net), ("interventions", changes)):
            self.assertEqual(
                [{k: str(v) for k, v in r.items()} for r in rows],
                lane_results.initial.old.read(self.output / (key + ".csv")),
            )

    def test_pair_is_not_a_role_credit_for_moving(self):
        for r in lane_results.initial.old.read(self.output / "paired.csv"):
            self.assertEqual(int(r["deliveredNet"]), int(r["deliveredFull"]) - int(r["deliveredRef"]))
            self.assertEqual(int(r["gain"]) - int(r["loss"]), int(r["deliveredNet"]))
            self.assertLessEqual(int(r["low"]), int(r["deliveredNet"]))
            self.assertGreaterEqual(int(r["high"]), int(r["deliveredNet"]))
