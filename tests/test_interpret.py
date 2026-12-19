"""Interpreters, on-turn confirmation, resource use and signed conditional observations."""

import csv
import gzip
import unittest
from collections import Counter
from fractions import Fraction
from types import SimpleNamespace
from unittest.mock import Mock

from strength import interpreter_view
from strength.adventure import interpret_banner as banner
from strength.adventure import interpret_checks as audit
from strength.adventure import interpret_fight as talk
from strength.adventure import interpret_group as group
from strength.adventure import interpret_languages as speakers
from strength.adventure import interpret_options as powers
from strength.adventure import interpret_report as report
from strength.adventure.grid_policy import RangeConflict


def evidence():
    order = [0, 4, 1, 5, 6, 2, 3, "first", "second", "third"]
    p, v, a, e, x = (0, 64), (1, 64), (0, 65), (2, 64), (1, 65)
    note = {
        "call": [1, 0, p, [v, (0, 63), e]],
        "operator": 2,
        "owner": 2,
        "round": 2,
        "payments": [[2, "spell", 1, 0, False]],
        "at": x,
        "walk": None,
        "passengers": [[0, p, 1], [1, a, 1], [2, x, 1], [3, (-1, 65), 1], [6, e, 2]],
    }
    messages = [
        [1, 1, 4, "offer", v, [[1, a, 5]], []],
        [1, 2, 1, "send", a, [[4, v, 5]], [[5, 10, False, True], 1, 0, 1]],
        [2, 1, 4, "repeat", v, [[6, e, 5]], [0]],
        [2, 4, 6, "reply", e, [[2, x, 5]], [1]],
    ]
    s = Counter(signal=1, trip=1, actor=3, cast=1, safe=15, present=4, patrol=4, slots=1)
    return [[s[n] for n in talk.FIELDS], note, messages, "", order]


def read(table):
    path = report.PUBLIC / (table + ".csv")
    opener = open if path.exists() else gzip.open
    with opener(path if path.exists() else path.with_suffix(".csv.gz"), "rt", encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


class Handoff(unittest.TestCase):
    def test_two_rounds_which_do_not_authorize_the_translator(self):
        row = audit.validate("square", evidence(), "yaris", 1)
        self.assertEqual((row["relayed"], row["relayRounds"], row["passes"]), (1, 1, 1))
        self.assertEqual((row["pcActions"], row["paidRelay"], row["carried"]), (1, 0, 1))

    def test_absent_translation_and_extra_cost(self):
        with self.assertRaisesRegex(ValueError, "unverified offer"):
            audit.validate("square", evidence(), "tilda", 1)
        with self.assertRaisesRegex(ValueError, "late relay"):
            audit.validate("square", evidence(), "extended", 1)
        row = evidence()
        row[2][2][-1] = [1]
        self.assertEqual(audit.validate("square", row, "extended", 1)["paidRelay"], 1)

    def test_no_unrevealed_interpreter(self):
        row = evidence()
        row[2].pop(0)
        with self.assertRaisesRegex(ValueError, "unconfirmed interpreter"):
            audit.validate("square", row, "either", 1)
        self.assertTrue(audit.validate("square", row, "known", 1)["ezAboard"])

    def test_no_decision_before_delivery(self):
        for omit in [2, 3]:
            row = evidence()
            row[2].pop(omit)
            with self.assertRaises(ValueError):
                audit.validate("square", row, "either", 1)

    def test_witness_is_actual_caster(self):
        row = evidence()
        row[2][-1][-2] = [[1, (0, 65), 10]]
        with self.assertRaisesRegex(ValueError, "missing permission"):
            audit.validate("square", row, "either", 1)

    def test_signature_and_distance(self):
        row = evidence()
        row[2][2][1] = 0
        with self.assertRaisesRegex(ValueError, "outside turn"):
            audit.validate("square", row, "either", 1)
        row = evidence()
        row[2][2][-2][0][2] = 10
        with self.assertRaises(RangeConflict):
            audit.validate("square", row, "either", 1)

    def test_no_borrowed_roll_or_duplicate(self):
        row = evidence()
        row[2].insert(2, row[2][1])
        with self.assertRaisesRegex(ValueError, "duplicate paid action"):
            audit.validate("square", row, "either", 1)
        row = evidence()
        row[2][1][-1][-1] = 0
        with self.assertRaisesRegex(ValueError, "bad check"):
            audit.validate("square", row, "either", 1)

    def test_cannot_relay_while_silenced(self):
        g = talk.Meeting.__new__(talk.Meeting)
        g.policy = talk.ARMS["tilda"]
        g.sight = Mock(return_value=True)
        p = SimpleNamespace(awake=True, silenced=True, i=5)
        q = SimpleNamespace(awake=True, silenced=False, i=6)
        self.assertFalse(g.contact(p, q))
        self.assertTrue(g.contact(p, q, gesture=True))
        q.awake = False
        self.assertFalse(g.contact(p, q, gesture=True))

    def test_table_and_seat_rotation(self):
        p = speakers.chance()
        self.assertEqual(p, Fraction(107, 330))
        self.assertEqual(sum(speakers.mass(m, p) for m in range(16)), 1)
        for seats in ((3, 1, 2, 0), (0, 1, 2, 3), (2, 0, 3, 1)):
            self.assertEqual(speakers.translate(1, seats), 1 << seats.index(0))
            self.assertEqual({speakers.translate(m, seats) for m in range(16)}, set(range(16)))

    def test_group_recovery_priority(self):
        self.assertFalse(banner.assist("early", 44, 44, 0, 35))
        self.assertTrue(banner.assist("down", 37, 44, 0, 35))
        self.assertFalse(banner.assist("hurt", 38, 44, 2, 35))
        self.assertTrue(banner.assist("early", 38, 44, 2, 35))
        self.assertTrue(banner.assist("hurt", 22, 44, 23, 35))
        self.assertFalse(banner.assist("down", 22, 44, 23, 35))

    def test_shared_wind(self):
        row = evidence()
        row[1]["group"] = [1, 1, 0, (0, 64), (1, 64), [40, 0, 2], [54, 14, 1], 120, 70, 1, 1]
        self.assertEqual(group.check_payment(row, 1, "square", "down")["raised"], 1)
        row[1]["group"][6][2] = 2
        with self.assertRaisesRegex(ValueError, "invalid bonus action"):
            group.check_payment(row, 1, "square", "down")

    def test_target_must_already_be_linked(self):
        row = evidence()
        row[2] = [
            [1, 2, 1, "request", (0, 65), [[6, (2, 64), 10]], [[5, 10, False, True], 1, 0, 1]],
            row[2][-1],
        ]
        with self.assertRaisesRegex(ValueError, "missing language"):
            audit.validate("square", row, "common", 1)
        self.assertEqual(audit.validate("square", row, "common", 1, fluent=2)["seenByCaster"], 1)
        person = powers.Resource.__new__(powers.Resource)
        person.hero = 1
        person.power = "speech"
        person.speaker = 1
        person.sight = Mock(return_value=True)
        a = SimpleNamespace(awake=True, silenced=False, i=1)
        e = SimpleNamespace(awake=True, silenced=False, i=6)
        self.assertTrue(person.contact(a, e))
        person.power = "mind"
        a.silenced = True
        self.assertTrue(person.contact(a, e))
        a.awake = False
        self.assertFalse(person.contact(a, e))

    def test_fallback_is_batch_wide(self):
        ok = {"primary": "square", "quarantined": {}}
        alt = {"primary": "alternating", "quarantined": {"square": ["bad"]}}
        self.assertEqual(report.select([ok, alt, ok]), "alternating")
        with self.assertRaises(ValueError):
            report.select([alt, {"primary": "square", "quarantined": {"alternating": ["bad"]}}])


class Reports(unittest.TestCase):
    def test_source_and_tables(self):
        report.verify()
        info = report.public()
        self.assertFalse(info["rankEligible"])
        self.assertEqual(info["primary"], "square")
        for name, n, _ in info["files"]:
            p = report.PUBLIC / name
            data = gzip.decompress(p.read_bytes()) if name.endswith(".gz") else p.read_bytes()
            self.assertEqual(len(data.splitlines()), n + 1, name)

    def test_outcomes_and_payment(self):
        for table in ("languages", "assignments", "tools", "recovery", "roster"):
            for row in read(table):
                n = int(row["n"])
                self.assertEqual(n, 7436 if row["identity"] == "13" else 572)
                self.assertEqual(sum(int(row[k]) for k in ("team", "dead", "open")), 4 * n)
                self.assertEqual(sum(int(row[k]) for k in ("patrol", "patrolDead", "patrolOpen")), 3 * n)
                self.assertEqual(int(row["sent"]), int(row["pending"]) + int(row["relayed"]))
                self.assertLessEqual(int(row["ownWind"]), int(row["ownMind"]))
                self.assertLessEqual(int(row["joined"]), int(row["arrival"]))
                self.assertLessEqual(int(row["ezAboard"]), int(row["seenByCaster"]))

    def test_both_veterans_and_earlier_signals(self):
        data = {(r["arm"], r["mode"]): r for r in read("languages") if r["identity"] == "13"}
        for k in ("square", "alternating"):
            self.assertEqual(int(data["yaris", k]["tilda"]), 0)
            self.assertEqual(int(data["tilda", k]["yaris"]), 0)
            self.assertEqual(int(data["common", k]["ezAboard"]), 0)
            r = data["either", k]
            self.assertEqual(int(r["relayed"]), int(r["answer"]) + int(r["unanswered"]))
            self.assertTrue(int(r["sent"]) > int(r["relayed"]) > int(r["nod"]) > int(r["ezAboard"]) > 0)

    def test_ability_control(self):
        data = read("tools")
        for r in data:
            if r["identity"] == powers.COMMERCE:
                self.assertEqual(r["activation"], r["spellPayments"])
            if r["identity"] in ("Ref", powers.KNOWLEDGE, powers.BANNER):
                self.assertEqual(r["activation"], "0")
            self.assertLessEqual(int(r["unusedSetup"]), int(r["activation"]))
        self.assertEqual(sum(int(r["cards"]) for r in read("availability")), 4366)
        self.assertEqual(sum(int(r["known/Tongues"]) for r in read("availability")), 58)

    def test_baselines(self):
        allrows = read("roster")
        ref = {(r["arm"], r["mode"]): r for r in allrows if r["identity"] == "Ref"}
        self.assertEqual(len(allrows), 548 * 2 * 2)
        for r in allrows:
            for k in ("team", "personal", "others", "patrol", "joined"):
                self.assertEqual(int(r[k + "Net"]), int(r[k]) - int(ref[r["arm"], r["mode"]][k]))
        self.assertEqual(len(read("overlap")), 188)

    def test_direction(self):
        summary = report.public()
        values = read("opposite")
        self.assertEqual(summary["reversed"], len(values))
        self.assertEqual(summary["both"], sum(int(r["both"]) for r in values))
        for r in values:
            self.assertLess((int(r["first"]) + int(r["second"])) * int(r["net"]), 0)

    def test_view(self):
        self.assertEqual(interpreter_view.render(), interpreter_view.PAGE.read_bytes())
        self.assertEqual(len(interpreter_view.model()["sheets"]["roster"]), 548)


class Station(unittest.TestCase):
    def test_two_registration_controls(self):
        from strength.adventure import patrol_sight as sight

        for lengths in sight.registration().values():
            self.assertEqual(lengths, {"old": 10, "shift": 15, "opening": 15, "south": 15})
        for mode in ("square", "alternating"):
            self.assertTrue(sight.link(mode, (0, 6), 1, 0, 60, "opening"))
            self.assertTrue(sight.link(mode, (-4, 9), 1, 0, 60, "shift"))
            self.assertFalse(sight.link(mode, (-4, 9), 1, 0, 60, "opening"))

    def test_touch_and_wall(self):
        from strength.adventure.patrol_sight import crosses

        self.assertTrue(crosses((0, 0), (5, 5), (0, 3), (3, 0)))
        self.assertFalse(crosses((0, 0), (5, 5), (2, 2), (2, 3)))
        self.assertFalse(crosses((0, 0), (5, 5), (1, 1), (4, 4)))

    def test_late_problem_cannot_decide_patrol(self):
        from strength.adventure.patrol_review import changed

        fields = talk.FIELDS
        out = [int(k == "station") for k in fields]
        modified = out.copy()
        modified[fields.index("patrol")] = 7
        with self.assertRaisesRegex(ValueError, "changed road"):
            changed(0, out, modified)

    def test_registered_results(self):
        from strength.adventure import patrol_review as review

        info = review.public()
        self.assertFalse(info["rankEligible"])
        self.assertEqual(info["legacyUse"], "diagnostic-only")
        t = read("station/station")
        self.assertEqual(len(t), 548 * 4 * 2)
        for r in t:
            self.assertEqual(r["arrival"], r["entered"])
            self.assertEqual(int(r["n"]), 572)
            self.assertLessEqual(int(r["changed"]), int(r["differentReach"]))
        if info["reversed"]:
            self.assertEqual(len(read("station/opposite")), info["reversed"])
        else:
            last = read("station/history")[-1]
            self.assertEqual((last["opposite-up"], last["opposite-down"]), ("0", "0"))
            self.assertFalse((review.PUBLIC / "opposite.csv.gz").exists())
        self.assertEqual(len(interpreter_view.model()["sheets"]["station"]), 548)

    def test_do_not_count_shared_openings_as_independent(self):
        changed = Counter()
        for r in read("station/contact"):
            if r["identity"] != "Ref" and r["mode"] == "square" and r["oldJoined"] != r["openingJoined"]:
                changed[r["seed"]] += 1
        self.assertEqual(sorted(changed.values()), [1, 22, 26])

    def test_unknown_is_not_dead(self):
        outcomes = read("station/fates")
        for r in outcomes:
            self.assertEqual(
                sum(int(r[k]) for k in ("safe", "dead", "stable", "dying", "standing", "unable")),
                int(r["n"]) * (3 if r["group"] == "patrol" else 4),
            )
        self.assertGreater(sum(int(r["stable"]) for r in outcomes), 0)

    def test_calls_are_a_subset_and_do_not_grant_alliance(self):
        from strength.adventure.patrol_call import METHODS

        selected = read("station/call/call")
        self.assertEqual(len(selected), 49 * len(METHODS))
        self.assertEqual(len({x["seed"] for x in selected}), 3)
        self.assertEqual(sum(int(r["joined"]) for r in selected), 0)
        self.assertEqual(sum(bool(int(r["treated"])) for r in selected if r["method"] == "inspect"), 48)
        rows = read("station/look/look")
        self.assertEqual(len(rows), 240)
        for r in rows:
            self.assertEqual((r["n"], r["arrival"]), ("286", r["checked"]))
            if r["plan"] == "hold":
                self.assertEqual(int(r["moves"]), 0)
        for r in read("station/look/steps"):
            self.assertGreater(int(r["moves"]), 0)
            self.assertTrue(int(r["heard"]) or int(r["noticed"]))

    def test_station_addendum_files(self):
        import json

        from strength.adventure import patrol_review
        from strength.adventure.live_pilot import sha

        root = patrol_review.PUBLIC
        for name in ("call", "look"):
            q = json.loads((root / name / "audit.json").read_bytes())
            self.assertFalse(q["rankEligible"])
            self.assertEqual(q.get("input", q.get("source")), sha((root / "audit.json").read_bytes()))
            if name == "call":
                self.assertEqual(q["code"], sha((report.HERE / "patrol_call.py").read_bytes()))
            for fn, h in q.get("scripts", {}).items():
                self.assertEqual(h, sha((report.HERE / fn).read_bytes()))
            for f, n, checksum in q["files"] if name == "look" else [q["file"]]:
                self.assertGreater(n, 0)
                self.assertEqual(sha((root / name / f).read_bytes()), checksum)

    def test_return_budget_is_on_the_passengers(self):
        import json

        from strength.adventure.live_pilot import sha

        parent = report.PUBLIC / "station"
        data = json.loads((parent / "return/audit.json").read_bytes())
        self.assertEqual(data["code"], sha((report.HERE / "patrol_return.py").read_bytes()))
        for path, h in data["dependencies"].items():
            self.assertEqual(sha((parent / path).read_bytes()), h)
        f, n, h = data["file"]
        self.assertEqual(sha((parent / "return" / f).read_bytes()), h)
        cases = read("station/return/return")
        self.assertEqual(n, len(cases))
        for row in cases:
            self.assertEqual(int(row["spentScroll"]) + int(row["spentSlot"]), 1)
            if row["spentScroll"] == "1":
                self.assertEqual(row["scrollRetained"], "0")
            if row["withReader"] == "1":
                self.assertEqual(row["scrollRetained"], "1")
            self.assertLessEqual(int(row["casters"]), min(int(row["known"]), int(row["seven"])))
        sample = [
            r
            for r in cases
            if r["group"] == "sample"
            and r["identity"] != "Ref"
            and "/" not in r["identity"]
            and r["mode"] == "square"
            and r["plan"] == "inspect"
        ]
        self.assertEqual(len(sample), 57)
        candidates = [r for r in sample if r["available"] == "1"]
        self.assertEqual((len(candidates), len({r["seed"] for r in candidates})), (11, 8))
        self.assertTrue(all(r["withReader"] == "1" and r["norUp"] == "1" for r in candidates))
        self.assertTrue(all(r["available"] == "0" for r in cases if r["group"] == "loss"))
