import unittest
from fractions import Fraction as F
from types import SimpleNamespace as NS
from unittest.mock import Mock

from strength.adventure import continuation_review as receipt
from strength.adventure import station_options as options
from strength.adventure import station_shortfalls as replay
from strength.adventure.captive_report import data


class Surface(unittest.TestCase):
    def test_south_even_if_waypoint_already_reached(self):
        floor = options.board.FLOOR
        guard = (-4, -11)
        foe = NS(
            pos=(-6, -10), size=2, reach=10, tiles=options.board.cells((-6, -10), 2)
        )
        g = NS(
            mode="square",
            sight_at=lambda *args: True,
            present=lambda: [foe],
            live=lambda: [foe],
            civilians=[guard],
            floor=floor,
        )
        for mode in ("square", "alternating"):
            g.mode = mode
            points, paid, left = options.escape(g, guard)
            self.assertTrue(left)
            self.assertEqual(options.board.travel(mode, points)[0], paid)
            self.assertLessEqual(paid, 30)
            self.assertGreater(
                options.board.between(mode, points[-1], 1, foe.pos, 2), 10
            )
        g.live = list
        self.assertIsNone(options.escape(g, guard))

    def test_seen_opening_not_target_location(self):
        floor = options.layout.layout(options.board.FLOOR, True)
        p = NS(
            pos=(2, 6),
            size=2,
            tiles=options.board.cells((2, 6), 2),
            can_move=True,
            awake=True,
            move=5,
            parity=0,
        )
        g = NS(
            mode="square",
            present=lambda: [p],
            floor=floor,
            civilians=[],
            sight_at=lambda *args: True,
        )
        path, fee, _ = options.toward_door(g, p)
        self.assertEqual((path[-1], fee), ((2, 7), 5))
        p.move = 0
        self.assertIsNone(options.toward_door(g, p))

    def test_axe_is_neither_an_extra_action_nor_a_free_opening(self):
        from strength.adventure.station_breach import Barrier

        p = NS(i="Garos", size=1, awake=True, hp=80, life=NS(maximum=136), pos=(2, 7))
        gate = Barrier(80)
        g = NS(
            tick=1,
            target=lambda _: None,
            enemy={"rendelith": NS(hp=0)},
            sight_at=lambda *args: True,
            room=NS(gate=gate),
            force=None,
            open_passage=Mock(),
            roll=lambda key: 17,
            advantage=lambda *args: 20,
            total=lambda key, n, sides: n * sides,
        )
        events = []
        self.assertFalse(options.attack_door(g, p, "longer", events))
        self.assertTrue(options.attack_door(g, p, "force", events))
        self.assertTrue(gate.blocked)
        self.assertTrue(options.attack_door(g, p, "thunder", events))
        self.assertEqual([x[4] for x in events[1:]], [36, 36, 36])
        self.assertFalse(gate.blocked)
        self.assertEqual(g.open_passage.call_count, 1)
        self.assertFalse(options.attack_door(g, p, "axe", events))


class Observations(unittest.TestCase):
    def test_evidence(self):
        result = receipt.verify()
        self.assertEqual(result["branches"], 114)
        self.assertEqual(result["intervals"], 288)
        raw = data(receipt.PUBLIC / "branches.csv")
        count = [t for t in raw if t["batch"] == "all"]
        self.assertEqual(sum(int(t["starts"]) for t in count), 21736)
        self.assertEqual(sum(int(t["observations"]) for t in count), 64898)
        for t in raw:
            self.assertEqual(t["rankEligible"], "False")
            self.assertLessEqual(int(t["lower"]), int(t["stayAway"]))
            self.assertLessEqual(int(t["stayAway"]), int(t["deployed"]))
            self.assertLessEqual(int(t["deployed"]), int(t["plusSupport"]))
            self.assertLessEqual(int(t["plusSupport"]), int(t["original"]))
            self.assertEqual(int(t["station"]), int(t["norStable"]) + int(t["norDead"]))
        for r in data(receipt.PUBLIC / "intervals.csv"):
            self.assertEqual(F(r["low"]), F(r["confirmed"]) - F(r["referenceRoom"]))
            self.assertEqual(F(r["high"]), F(r["confirmed"]) + F(r["actorRoom"]))

    def test_each_exception(self):
        n = replay.verify()
        checked = data(replay.PUBLIC / "review.csv")
        self.assertEqual(len(checked), n)
        self.assertEqual(
            sum(r["rule"] == "prior" for r in checked),
            len(data(receipt.PUBLIC / "cases.csv")),
        )
        self.assertTrue(
            any(
                r["case"] == "courtyard" and int(r["walk"]) == 10 and int(r["escaped"])
                for r in checked
            )
        )
        self.assertTrue(
            any(
                r["case"] == "cap" and r["rule"] == "force" and r["opened"] == "1"
                for r in checked
            )
        )
        self.assertTrue(
            any(
                r["case"] == "cap" and r["rule"] == "step" and r["end"] == "fallen"
                for r in checked
            )
        )
        for r in checked:
            self.assertEqual(sum(int(r[k]) for k in ("safe", "dead", "unknown")), 4)


class Handoff(unittest.TestCase):
    def test_handoff_costs_and_unique_delivery(self):
        from strength.adventure import station_transfer as exchange

        self.assertEqual(exchange.verify(), 7)
        entries = data(exchange.PUBLIC / "handoff.csv")
        trial = {
            k: [e for e in entries if e["plan"] == k]
            for k in ("ask", "step", "force", "tool")
        }
        self.assertEqual(
            [(t["cost"], t["finalWalk"]) for t in trial["step"]], [("2", "5")]
        )
        self.assertTrue(all(t["delivery"] == "0" for t in trial["ask"]))
        for k, cost in (("force", 6), ("tool", 65)):
            self.assertEqual([int(t["cost"]) for t in trial[k]], [cost, cost])
            self.assertTrue(
                all(t["delivery"] == "1" and t["finalWalk"] == "10" for t in trial[k])
            )
        # The second method at the same door is an alternative, not another payment.
        delivered = {
            (t["seed"], t["repeat"], t["role"], t["name"], t["grid"])
            for t in entries
            if int(t["delivery"])
        }
        self.assertEqual(len(delivered), 3)
        self.assertTrue(all(t["rankEligible"] == "False" for t in entries))

    def test_clocks_reuse_old_attempts(self):
        from collections import Counter

        from strength.adventure import station_earlier as breach

        self.assertEqual(breach.verify(), 304)
        rows = data(breach.PUBLIC / "comparison.csv")
        self.assertEqual(
            len(
                {
                    (t["seed"], t["repeat"], t["origin"], t["style"], t["name"])
                    for t in rows
                }
            ),
            19,
        )
        self.assertTrue(
            all(t["grid"] == "square" and t["rankEligible"] == "False" for t in rows)
        )
        won = [t for t in rows if t["handed"] == "1"]
        self.assertEqual({(t["seed"], t["repeat"]) for t in won}, {("3621030260", "4")})
        counts = Counter((x["tape"], x["timing"], x["option"]) for x in won)
        self.assertEqual(
            [
                counts[a, b, c]
                for a in ("relative", "ordered")
                for b in ("first", "later")
                for c in ("step", "force", "thunder", "axe")
            ],
            [0, 8, 8, 8, 0, 0, 8, 0, 0, 0, 5, 8, 0, 0, 0, 8],
        )


class SecondTrip(unittest.TestCase):
    def test_declared_trip(self):
        from strength.adventure import return_clocks as policy

        self.assertEqual(
            policy.verify(),
            {"payments": 38, "journeys": 114, "effects": 528, "acceptance": 114},
        )
        payments = data(policy.PUBLIC / "payments.csv")
        journey = data(policy.PUBLIC / "journeys.csv")
        for table in (payments, journey):
            self.assertTrue(all(t["rankEligible"] == "False" for t in table))
        for grid, n, paid, group, tries, wins in (
            ("square", 3198, 928, 105, [40, 98, 105], [0, 1, 1]),
            ("alternating", 3311, 939, 83, [26, 76, 83], [0, 0, 0]),
        ):

            def total(field, g=grid):
                return sum(int(row[field]) for row in payments if row["grid"] == g)

            self.assertEqual(
                (total("departed"), total("threshold"), total("joint"), total("spare")),
                (n, paid, group, 0),
            )
            for i, k in enumerate(policy.MODES):
                sub = [t for t in journey if t["mode"] == k and t["grid"] == grid]
                self.assertEqual(sum(int(x["trials"]) for x in sub), 8 * tries[i])
                self.assertEqual(sum(int(x["handoff"]) for x in sub), wins[i])
                self.assertEqual(
                    sum(int(x["saved"]) + int(x["dead"]) + int(x["open"]) for x in sub),
                    4 * 8 * tries[i],
                )

    def test_reader_must_be_here(self):
        from strength.adventure.return_clocks import alternate

        team = [[0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0] for _ in range(4)]
        team[1][4] = team[1][13] = 1
        team[2][13] = 1
        land = [0, 0, [0, 1, 2, 3], 1]
        result = alternate(land, team)
        self.assertEqual(
            (result["changedReader"], result["anyOpen"], result["limitedOpen"]),
            (1, 1, 0),
        )
        team[1][1] = 0
        land[2].remove(1)
        self.assertFalse(alternate(land, team)["anyOpen"])
        team[2][9] = team[2][10] = 1
        self.assertTrue(alternate(land, team)["limitedOpen"])
        team[2][10] = 0
        self.assertFalse(alternate(land, team)["limitedOpen"])
        land[2].remove(0)
        team[0][1] = 0
        self.assertTrue(alternate(land, team)["limitedOpen"])

    def test_matching_starts_and_bounds(self):
        from strength.adventure import return_clocks as policy
        from strength.road_overview import interruption_controls

        variants = interruption_controls()
        bounds = data(policy.PUBLIC / "acceptance.csv")
        groups = {tuple(t[k] for k in policy.KEY) for t in bounds}
        for g in groups:
            arms = {
                t["batch"]: t for t in bounds if tuple(t[k] for k in policy.KEY) == g
            }
            owner, style, name, grid = g
            for b, row in arms.items():
                high = [
                    int(row[k])
                    for k in (
                        "priorCap",
                        "loanOpenCap",
                        "ownOpenCap",
                        "timedForkCap",
                        "earned",
                    )
                ]
                self.assertEqual(high, sorted(high, reverse=True))
                changes = variants[owner][grid][b][style + "/" + name]
                self.assertEqual(len(changes), 7)
                self.assertEqual(
                    [x - changes[3] for x in changes[3:]],
                    [high[0] - z for z in high[:-1]],
                )
            for k in (
                "denominator",
                "earned",
                "priorCap",
                "loanOpenCap",
                "ownOpenCap",
                "timedForkCap",
            ):
                self.assertEqual(
                    int(arms["all"][k]), int(arms["a"][k]) + int(arms["b"][k])
                )
        for row in data(policy.PUBLIC / "effects.csv"):
            self.assertEqual(F(row["net"]), F(row["extra"]) - F(row["extraRef"]))
            seq = [
                F(row[k + "Low"]) for k in ("prior", "loan", "personal", "short")
            ] + [F(row[k + "High"]) for k in ("short", "personal", "loan", "prior")]
            self.assertEqual(seq, sorted(seq))


class ArrivalTime(unittest.TestCase):
    def test_boundary_and_denominators(self):
        from strength.adventure import station_deadline as entry

        self.assertEqual(entry.verify(), [456, 288])
        waits = data(entry.PUBLIC / "waits.csv")
        for t in waits:
            self.assertEqual(int(t["opportunities"]), 8 * int(t["arrived"]))
            self.assertEqual(
                int(t["lostReceipt"]) + int(t["retained"]), int(t["confirmed"])
            )
        for g, arrived, expired, confirmed, lost, exact in (
            ("square", 3149, 814, 500, 121, 36),
            ("alternating", 3017, 689, 405, 79, 13),
        ):
            sample = [
                x
                for x in waits
                if x["grid"] == g and x["phase"] == "trail" and x["batch"] == "all"
            ]
            self.assertEqual(
                [
                    sum(int(x[k]) for x in sample)
                    for k in (
                        "arrived",
                        "expired",
                        "confirmed",
                        "lostReceipt",
                        "exactLoss",
                    )
                ],
                [arrived, expired, confirmed, lost, exact],
            )
        self.assertTrue(
            all(int(t["lostReceipt"]) == 0 for t in waits if t["phase"] != "trail")
        )

    def test_militia_can_watch_without_stealing_a_character(self):
        import json
        import lzma

        from strength.adventure import station_deadline as entry

        n = 0
        with lzma.open(entry.PUBLIC / entry.TAPE) as source:
            for raw in source:
                seed, rows = json.loads(raw)
                for _, v in rows:
                    if v[12] == 4 and v[13]:
                        self.assertTrue(set(v[13]) <= {4, 5, 6})
                        n += 1
                        entry.verify_route(v, seed, v[0])
                        v[13] = [v[14][0]]
                        with self.assertRaises(ValueError):
                            entry.verify_route(v, seed, v[0])
        self.assertEqual(n, 8)
