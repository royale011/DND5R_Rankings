"""The outcome must follow the events. Work on copies of the signed observations only."""

import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest.mock import patch

from strength.adventure.validation import digest
from strength.storage import ROOT

ORIGINAL = ROOT / "docs/work-notes/life-20261230"
FIXED = ROOT / "docs/work-notes/life-repair-20261230"
LIFE = "Cleric/Life Domain/XPHB"


def load(path):
    return json.loads(path.read_bytes())


class Local(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(
            patch.object(
                sys,
                "path",
                [
                    str(ROOT / "tools" / name)
                    for name in ("adventure_life", "adventure_increment")
                ]
                + sys.path,
            )
        )


class Corridor(Local):
    def setUp(self):
        super().setUp()
        from shaft_check import outcome

        self.evaluate = outcome
        self.group = load(ORIGINAL / "shaft-visits.json")["witnesses"]

    def reject(self, name, mutate):
        v = self.group[name]
        original = v["trace"]
        self.assertEqual(self.evaluate(v["key"], v["slot"], original)["newReceipt"], 1)
        sample = deepcopy(original)
        mutate(sample["post"])
        self.assertNotEqual(original, sample)
        with self.assertRaises(ValueError):
            self.evaluate(v["key"], v["slot"], sample)
        self.assertEqual(self.evaluate(v["key"], v["slot"], original)["newReceipt"], 1)

    def test_equipment_must_leave_with_people(self):
        # The original carrier, the helper on their second trip, and a
        # rescuer who reaches the threshold but never actually steps out.
        self.reject("touch", lambda p: p[10].__delitem__(slice(6, None)))
        self.reject("helper", lambda p: p[10].__delitem__(slice(-2, None)))
        self.reject("helper", lambda p: p[10].pop())
        self.reject("touch", lambda p: p[10].pop(-1))
        self.reject("touch", lambda p: p[10].pop(5))
        self.reject("word", lambda p: p[10].pop(-4))
        self.reject("touch", lambda p: p[7].append(p[7][-1]))
        self.reject("helper", lambda p: p[10][-1].__setitem__(3, p[0]))
        self.reject("touch", lambda p: p[10][2].__setitem__(5, 0))
        self.reject("helper", lambda p: p[10].pop(9))

    def test_death_saves_and_treatment(self):
        self.assertEqual(self.group["touch"]["trace"]["land"][4][2][9], 1)
        self.reject("touch", lambda p: p[10][1].__setitem__(3, 1))
        self.reject("touch", lambda p: p[10].pop(1))
        self.reject("touch", lambda p: p[10].insert(1, p[10][1].copy()))
        self.reject("touch", lambda p: p[10][1].__setitem__(3, 20))
        self.reject("touch", lambda p: p[10][3][3].__setitem__(0, 1))
        self.reject("touch", lambda p: p[12][2].__setitem__(0, 10))
        self.reject("touch", lambda p: p[12][1][7].__setitem__(0, p[11][1][7][0]))
        self.reject("helper", lambda p: p[9].__setitem__(3, 0))

    def test_consistent_lie_is_not_a_witness(self):
        # Remove a person throughout the summary while still claiming they walked out.
        def omit(p):
            self.assertEqual(p[7], [0, 1, 2, 3])
            p[7].remove(0)
            p[9][0] = p[9][4] = 14
            p[8].update(crossed=3, food=3, water=6)

        self.reject("touch", omit)

        def contradict(p):
            p[10][1][3:] = [1, 0, 0, 0, 1]

        self.reject("touch", contradict)

    def test_care_must_precede_wait(self):
        self.reject("checks", lambda p: p[10][1].__setitem__(slice(4, 6), [1, 1]))
        self.reject("checks", lambda p: p[10].pop(1))
        self.reject("checks", lambda p: p[10][2].__setitem__(3, 3))
        self.reject("checks", lambda p: p[10].pop(2))
        self.reject("checks", lambda p: p.__setitem__(4, 1))
        self.reject("checks", lambda p: p[10][1].__setitem__(3, 1))

    def test_sheet_is_independent_of_reported_total(self):
        from shaft_cards import audit

        def hand(speed):
            seat = NS(speed=speed, actor={"Medicine": NS(modifier=0, floor=1)})
            return NS(kit=NS(apply=lambda: NS(hand=NS(entry=NS(seat=seat)))))

        cards = [hand(n) for n in (30, 30, 30, 40)]
        v = self.group["checks"]["trace"]
        self.assertEqual(audit(cards, v)["medicine"], 1)
        sample = deepcopy(v)
        sample["post"][10][1][-1] += 1
        with self.assertRaisesRegex(ValueError, "medicine"):
            audit(cards, sample)
        with self.assertRaisesRegex(ValueError, "allowance"):
            audit([hand(30)] * 4, v)


def person(i, hp, limit, dead=False):
    return NS(i=i, hp=hp, active=True, life=NS(maximum=limit, dead=dead))


class Preserve(Local):
    def test_no_new_target_or_changed_priority(self):
        from support13 import initial_shares, shares

        patients = [person(1, 0, 94), person(6, 0, 45), person(2, 40, 94)]
        self.assertEqual([n for _, n in initial_shares(patients)], [33, 22, 7])
        self.assertEqual([n for _, n in shares(patients)], [36, 22, 7])
        self.assertEqual([p.hp for p in patients], [0, 0, 40])
        stand = [person(3, 0, 94), person(2, 6, 93), person(1, 49, 108)]
        self.assertEqual([n for _, n in shares(stand)], [47, 13, 5])
        self.assertEqual(shares([person(0, 0, 40, True), person(1, 21, 41)]), [])
        with self.assertRaises(ValueError):
            shares([patients[0]] * 2)
        for bad in (True, 1.5, -1, 66):
            with self.assertRaises(ValueError):
                shares(patients, bad)

    def test_all_pool_sizes_and_order(self):
        from support13 import initial_shares, shares
        from itertools import permutations

        for team in permutations(
            [person(2, 0, 45), person(3, 0, 93), person(0, 18, 107), person(1, 21, 45)]
        ):
            for pool in range(66):
                a = initial_shares(team, pool)
                b = shares(team, pool)
                self.assertEqual([p.i for p, n in a], [p.i for p, n in b])
                left = pool - sum(x for p, x in a)
                for (p, base), (q, value) in zip(a, b, strict=True):
                    self.assertIs(p, q)
                    carry = min(left, q.life.maximum // 2 - q.hp - base)
                    self.assertEqual(value, base + carry)
                    left -= carry
                self.assertTrue(0 <= left <= pool)
                self.assertEqual(
                    sum(n for _, n in b),
                    min(pool, sum(p.life.maximum // 2 - p.hp for p, n in b)),
                )

    def test_full_allocations_stay_intact(self):
        from support13 import shares

        for patients, want in [
            ([(0, 93), (0, 45), (22, 65)], [33, 22, 10]),
            ([(0, 107), (0, 45), (44, 120)], [33, 22, 10]),
            ([(0, 107), (0, 65)], [33, 32]),
            ([(0, 1), (0, 11), (40, 81)], [5]),
            ([(0, 201), (0, 201), (0, 201)], [22, 22, 21]),
        ]:
            people = [person(i, h, m) for i, (h, m) in enumerate(patients)]
            self.assertEqual([n for _, n in shares(people)], want)


class Reconciliation(unittest.TestCase):
    def test_all_inputs_are_accounted_for(self):
        proof = load(FIXED / "cards.json")
        self.assertEqual(len(set(proof["openings"])), 15)
        self.assertEqual(proof["retries"], [308])
        counts = proof["counts"]
        self.assertEqual(
            (counts["first"], counts["retry"], counts["completed"]), (148, 96, 244)
        )
        self.assertEqual(
            (counts["moves"], counts["saves"], counts["medicine"]), (2022, 200, 32)
        )
        self.assertEqual(
            proof["original"], load(ORIGINAL / "shaft-return.json")["source"]
        )
        patch = load(FIXED / "revision.json")
        self.assertEqual(patch["source"]["original"], proof["original"])
        self.assertEqual(patch["seal"], digest(patch["source"]))
        self.assertFalse(patch["eligible"])
        self.assertEqual(
            patch["scan"], {"routes": 38896, "casts": 7973, "recoverable": 32}
        )
        self.assertEqual(patch["totals"]["paired"], 7 * 8 * 2)
        self.assertEqual(patch["totals"]["unchangedControl"], 16)
        self.assertEqual(
            {q["point"][0] for q in patch["records"]}, {23, 142, 250, 395, 511}
        )
        self.assertEqual(len({tuple(q["point"]) for q in patch["records"]}), 32)
        for q in patch["records"]:
            self.assertEqual(q["old"][:5], q["new"][:5])
            self.assertEqual(q["old"][6:], q["new"][6:])
            self.assertEqual(q["old"][3], q["new"][4] + 1)
            self.assertLessEqual(q["first"], q["seq"])
            left = 65 - sum(x[4] for x in q["old"][5])
            for old, new in zip(q["old"][5], q["new"][5], strict=True):
                self.assertEqual(old[:2] + old[5:], new[:2] + new[5:])
                add = min(left, old[3] // 2 - old[2])
                self.assertEqual(new[2:5], [old[2] + add, old[3], old[4] + add])
                left -= add
            self.assertEqual(left, 0)
        self.assertEqual(load(FIXED / "examples.json")["basis"], digest(patch))

    def test_fixed_openings_and_exact_weights(self):
        base = load(ORIGINAL / "triage.json")
        patch = load(FIXED / "revision.json")
        revised = load(FIXED / "triage.json")
        compare = load(FIXED / "triage-pairs.json")
        self.assertFalse(revised["eligible"] or compare["eligible"])
        self.assertEqual(compare["basis"], digest(revised))
        self.assertEqual(revised["revision"]["earlier"], digest(base))
        self.assertEqual(revised["revision"]["patch"], digest(patch))

        def indexed(record):
            result = {tuple(r[:-1]): Counter(r[-1]) for r in record["totals"]}
            self.assertEqual(len(result), 108)
            return result

        prior = indexed(base)
        now = indexed(revised)
        flips = []
        for row in patch["records"]:
            j, g, b = row["point"]
            mass = row["weight"]
            if row["delta"].get("delivered"):
                flips.append((j, g, b, mass))
            for batch in (str(j // 286 + 1), "all"):
                counts = prior["care", g, "station", LIFE, batch]
                counts.update({k: x * mass for k, x in row["delta"].items()})
        self.assertEqual(prior, now)
        self.assertEqual(len(flips), 6)
        self.assertEqual({p[:2] for p in flips}, {(250, "alternating")})
        self.assertEqual(sum(x[-1] for x in flips), 430000000000)
        self.assertEqual(
            revised["revision"]["lifeStationChanges"],
            [[250, "alternating", 15000000000000, 34350000000000]],
        )
        self.assertEqual(len(compare["pairs"]), 96)
        for arm, g, d, role, k, values in compare["pairs"]:
            cells = Counter(values)
            self.assertEqual(cells["11"] + cells["10"], now[arm, g, d, role, "all"][k])
            self.assertEqual(cells["11"] + cells["01"], now[arm, g, d, "Ref", "all"][k])
        self.assertEqual(len(compare["changes"]), 24)
        for action, grid, day, actor, counts in compare["changes"]:
            c = Counter(counts)
            a, b = ("original", "linked") if action == "team" else ("linked", "care")
            for k in (
                "delivered",
                "earned12",
                "dead",
                "safe",
                "protected",
                "leftBeforeFort",
                "arrived",
                "acquired",
            ):
                self.assertEqual(
                    c[k + "MoreUnits"] - c[k + "LessUnits"],
                    now[b, grid, day, actor, "all"][k]
                    - now[a, grid, day, actor, "all"][k],
                )

    def test_actor_observation(self):
        actual = load(FIXED / "example.json")
        case = next(
            r
            for r in load(FIXED / "revision.json")["records"]
            if r["point"] == actual["point"]
        )
        for part, standing in (("before", 0), ("after", 1)):
            q = actual[part]
            self.assertEqual(q["evidence"], case[part])
            self.assertIn([9, "hurt", 2, "Fireball/2", 18, standing], q["log"])
            self.assertEqual(q["result"]["lateReceipt"], standing)
            self.assertEqual(q["result"]["dead"], 2)
