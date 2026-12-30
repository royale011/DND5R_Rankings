import json
import unittest
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace as Item

from strength import afterguard_view
from strength.adventure import afterguard_exact as exact
from strength.adventure import afterguard_path as path
from strength.adventure import afterguard_policy as rule
from strength.adventure import afterguard_report as report
from strength.adventure import afterguard_word as word
from strength.adventure import grid_policy
from strength.adventure import recontact_watch as contact
from strength.adventure.rescue_targets import Casualty
from strength.adventure.sortie_results import rows

SECURE = rule.Watch(True, True, 0, 0, 0, 0, True, 1)


class Recovery(unittest.TestCase):
    def test_watch(self):
        for issue in ("threats", "pending", "dying", "ongoing"):
            self.assertFalse(replace(SECURE, **{issue: 1}).safe(20))
        for issue in ("clear", "intervened", "refuge"):
            self.assertFalse(replace(SECURE, **{issue: False}).safe(20))
        self.assertFalse(replace(SECURE, observers=0).safe(20, need_observer=True))

    def test_interruption_and_completion(self):
        w = replace(SECURE, interruption=35, deadline=34)
        self.assertTrue(w.accepts(34))
        self.assertFalse(w.accepts(35))
        self.assertFalse(replace(w, inclusive=False).accepts(34))
        self.assertFalse(replace(w, deadline=None).accepts(35))
        self.assertFalse(w.accepts(34, entered=False))
        self.assertFalse(w.accepts(34, delivered=False))

    def test_long_rest(self):
        self.assertTrue(SECURE.accepts(25))
        self.assertFalse(SECURE.accepts(25, refreshed=True, rest_proved=True))
        self.assertFalse(SECURE.accepts(25, refreshed=True, chapter_allows=True))
        self.assertTrue(SECURE.accepts(25, refreshed=True, rest_proved=True, chapter_allows=True))
        self.assertFalse(
            replace(SECURE, deadline=24).accepts(25, refreshed=True, rest_proved=True, chapter_allows=True)
        )

    def test_stability(self):
        self.assertEqual(rule.due(2, 4), 2402)
        for args in ((-1, 1), (4, 0), (5, 5), (2, True)):
            with self.assertRaises(ValueError):
                rule.due(*args)
        self.assertEqual(rule.window(6, iter([9, 8, 8, 11]), 11), [6, 8, 9])
        with self.assertRaises(ValueError):
            rule.window(6, [5])

    def test_rolling_conditions(self):
        person = Casualty(25, 25, True)
        person.harm(25)
        person.stabilize()
        person.harm(2)
        self.assertFalse(person.stable)
        self.assertTrue(person.dying)
        person.stabilize()
        self.assertTrue(person.heal(1))
        self.assertFalse(person.stable)

    def test_ready(self):
        self.assertEqual(exact.ready(12, 7, {7}, {1: 605, 0: 2421, 8: 601}), (605, {1, 8}))
        self.assertEqual(exact.ready(12, 7, {0}, {1: 605, 7: 622}), (622, {1, 7}))
        self.assertEqual(exact.ready(12, 7, set(), {7: 622, 1: 622}), (622, {1, 7}))
        self.assertIsNone(exact.ready(12, 7, {8}, {7: 622}))
        self.assertIsNone(exact.ready(12, 7, {1}, {8: 622}))

    def test_word_does_not_heal(self):
        g = Item(tick=21, roll=lambda k, n: 7, party=[], blessing=lambda _: False)
        p = Item(stun=("word", "a", 16), aura=0, saves=(0, 0, 9), i=0, hp=0)
        self.assertEqual(word.constitution(g, p, 21, "stun-end"), [21, 0, 7, 9, 16, 1])
        self.assertIsNone(p.stun)
        self.assertFalse(p.hp)

    def test_no_action_on_failure(self):
        g = Item(tick=3, roll=lambda k, n: 6, party=[], blessing=lambda _: False)
        p = Item(stun=("word", "a", 16), aura=0, saves=(0, 0, 9), i=0, hp=0)
        self.assertEqual(word.constitution(g, p, 3, "stun-end")[-1], 0)
        self.assertTrue(p.stun)

    def test_movement(self):
        line = frozenset((x, -17) for x in range(4))
        for mode in grid_policy.MODES:
            self.assertIsNone(path.find(mode, line, (0, -17), 5, False, frozenset({(1, -17)}), (3, -17)))
            self.assertEqual(
                path.find(mode, line, (0, -17), 10, False, frozenset({(1, -17)}), (3, -17)).turns, 1
            )
            self.assertEqual(path.find(mode, line, (0, -17), 10, True, frozenset(), (3, -17)).turns, 2)
            self.assertIsNone(path.find(mode, line - {(1, -17)}, (0, -17), 30, False, frozenset(), (3, -17)))

    def test_whole_grid(self):
        sample = {m: {"a": 0, "b": 1} for m in grid_policy.MODES}

        def check(m, k, n):
            grid_policy.consistent(m != "square" or n == 0, "not matched")

        self.assertEqual(grid_policy.choose(sample, check)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(sample, lambda *a: grid_policy.consistent(False, "both"))

    def test_cutoff(self):
        state = {"disabled": 30, "world": "possessing"}
        self.assertEqual(contact.confirmed(state, 30), "???")
        self.assertEqual(contact.confirmed({**state, "disabled": 29}, 30), "Y??")
        self.assertEqual(contact.confirmed({**state, "world": "dead-after-return"}, 30), "??Y")
        for m in grid_policy.MODES:
            self.assertEqual(contact.access(m), 40)


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.note = report.public()
        cls.people = rows(report.PUBLIC / "roster.csv.gz")
        cls.events = rows(report.PUBLIC / "events.csv.gz")

    def test_receipts(self):
        self.assertFalse(self.note["rankEligible"])
        pins = report.verify()
        self.assertEqual(self.note["station"]["data"], pins["raw"])
        self.assertEqual(self.note["verifiedHands"], [34650, pins["distinct"]])
        self.assertEqual(self.note["station"]["counts"]["n"], 95936)
        for item in (
            self.note["grid"]["selection"],
            self.note["workshop"]["grid"],
            *(q["grid"] for q in self.note["entry"].values()),
        ):
            self.assertEqual(item, {"primary": "square", "quarantined": {}})

    def test_totals(self):
        self.assertEqual(len(self.people), 548 * 3 * 2)
        for r in self.people:
            self.assertEqual(int(r["n"]), 572)
            self.assertEqual(int(r["personal"]) + int(r["others"]), int(r["team"]))
            self.assertEqual(sum(int(r[k]) for k in ("team", "dead", "open")), 2288)
        for m, n, paid in (("square", 1698, 457), ("alternating", 1348, 486)):
            kept = [
                r for r in self.people if r["mode"] == m and r["plan"] == "actual" and r["identity"] != "Ref"
            ]
            self.assertEqual(sum(int(r["joined"]) for r in kept), n)
            self.assertEqual(sum(int(r["waiting"]) for r in kept), paid)

    def test_early_speaker(self):
        r = next(
            r
            for r in self.events
            if r["seed"] == "7627130130"
            and r["identity"] == "Paladin/Oath of the Holy/WoW"
            and r["plan"] == "actual"
            and r["mode"] == "square"
        )
        self.assertEqual(
            tuple(int(r[k]) for k in ("clear", "action", "finish", "keepTick")), (19, 613, 620, 2418)
        )
        self.assertEqual(r["method"], "asleep")
        self.assertEqual([r["limit1"], r["limit2"]], ["0", "1"])

    def test_emergency(self):
        c = [r for r in self.events if r["constitution"] != "[]" and r["plan"] == "handoff"]
        self.assertEqual(len(c), 2)
        for r in c:
            self.assertEqual(json.loads(r["constitution"])[0], [27, 1, 19, 9, 16, 1])
            self.assertEqual(r["finish"], "1213")
            self.assertEqual(r["method"], "dead")

    def test_waits(self):
        self.assertEqual(len(self.events), 3234 + 3354)
        for r in self.events:
            self.assertEqual(r["canWait"], "1")
            if r["stage"] == "home":
                self.assertEqual(r["met"], "0")
            for _, t, d, w, _ in json.loads(r["timeline"]):
                self.assertEqual(w, rule.due(t, d))
                self.assertLess(int(r["ready"]) + int(r["care"]), t + 600)
            if r["met"] == "1":
                self.assertLess(int(r["action"]), int(r["finish"]))
                self.assertEqual(r["allDice"], "1")

    def test_separate_returns(self):
        delayed = rows(report.PUBLIC / "following.csv")
        self.assertEqual(len(delayed), 103)
        self.assertEqual(
            Counter(r["mode"] for r in delayed if r["handed"] == "1"), {"square": 10, "alternating": 16}
        )
        self.assertTrue(all(int(r["delay"]) >= 14400 for r in delayed if r["handed"] == "1"))

    def test_workshop_door_and_vessel(self):
        checks = rows(report.PUBLIC / "contact.csv.gz")
        self.assertEqual(len(checks), 5120)
        self.assertEqual({x["same"] for x in checks}, {"1"})
        self.assertEqual(sum(int(x["loss"]) >= 0 for x in checks), 1600)
        self.assertTrue(all(r["door"][1] == "?" for r in checks if int(r["loss"]) >= 0))

    def test_timing(self):
        data = rows(report.PUBLIC / "schedules.csv")
        self.assertEqual(len(data), 72)
        self.assertTrue(all(int(x["n"]) == 64 for x in data))
        for stage, count in [("two", 0), ("one", 12)]:
            self.assertEqual(
                sum(
                    int(x["different"])
                    for x in data
                    if x["gate"] == stage
                    and x["mode"] == "square"
                    and x["who"] == "Cleric"
                    and x["cut"] == "turn"
                ),
                count,
            )

    def test_reversals(self):
        history = rows(report.PUBLIC / "history.csv")
        self.assertEqual(sum(int(t["n"]) for t in history[-2:]), 17504)
        self.assertEqual(self.note["station"]["opposite"], 0)
        self.assertTrue(any(r["opposite"] == "1" for r in rows(report.PUBLIC / "confirmations.csv")))

    def test_page(self):
        self.assertEqual(afterguard_view.render(), afterguard_view.PAGE.read_bytes())

    def test_short_rest_is_at_most_an_opportunity(self):
        checks = rows(report.PUBLIC / "rest.csv.gz")
        for m, n, over, possible in (("square", 457, 224, 52), ("alternating", 486, 297, 67)):
            sample = [r for r in checks if r["mode"] == m]
            self.assertEqual(len(sample), n)
            self.assertEqual(sum(int(r["hour"]) for r in sample), over)
            self.assertEqual(sum(bool(int(r["possible"])) for r in sample), possible)
            for r in sample:
                mask = sum(1 << i for i, t in enumerate(r["availableRounds"].split("/")) if int(t) >= 600)
                self.assertEqual(mask, int(r["possible"]))
                self.assertEqual(mask.bit_count(), int(r["persons"]))

    def test_crossed_objectives(self):
        paired = rows(report.PUBLIC / "paired.csv.gz")
        for who, shared, trade in (("Cleric", 21, 11), ("Ref", 15, 3)):
            group = [r for r in paired if r["who"] == who and r["mode"] == "square" and r["cut"] == "turn"]
            self.assertEqual(len(group), 128)
            self.assertEqual(sum(int(t["allKnown"]) for t in group), 7)
            self.assertEqual(sum(int(t["endpointsKnown"]) for t in group), shared)
            self.assertEqual(sum(int(t["samePoints"]) for t in group), trade)
            for t in group:
                if t["samePoints"] == "1":
                    self.assertEqual((t["now"], t["two"]), ("Y--", "-Y-"))

    def test_no_cross_branch_or_imputed_awards(self):
        for r in rows(report.PUBLIC / "roster.csv.gz"):
            if r["plan"] != "actual":
                continue
            for h in range(1, 5):
                self.assertLessEqual(int(r["exact" + str(h)]), exact.UNIT * int(r["joined"]))
                self.assertLessEqual(int(r["limit" + str(h)]), int(r["joined"]))
        self.assertEqual(
            sum(int(r["only"]) for r in rows(report.PUBLIC / "openings.csv") if r["mode"] == "square"), 131
        )

    def test_care_is_timed_and_paid(self):
        data = rows(report.PUBLIC / "care.csv.gz")
        self.assertEqual(len(data), 163 * 13)
        for r in data:
            if int(r["cast"]) < 0:
                continue
            self.assertGreater(int(r["hp"]), 0)
            self.assertGreater(int(r["handed"]), int(r["cast"]))
            if int(r["hours"]):
                self.assertLessEqual(int(r["handed"]), int(r["clear"]) + 600 * int(r["hours"]))
        models = afterguard_view.model()
        self.assertEqual(models["care"]["square/2/0"][:3], [8, 71, 69])
        self.assertEqual(models["care"]["square/2/10"][:3], [8, 9, 9])
        self.assertEqual(models["stage"]["alternating/1/10"][:3], [64, 67, 41])

    def test_the_waiting_runner_is_real(self):
        events = rows(report.PUBLIC / "stage.csv.gz")
        self.assertEqual(len(events), 153 * 12)
        shared = [
            r
            for r in events
            if r["mode"] == "alternating"
            and r["seed"] == "7627130152"
            and r["hours"] == "1"
            and r["lead"] == "10"
        ]
        self.assertEqual(len(shared), 21)
        for r in shared:
            self.assertTrue(r["identity"].startswith("Monk"))
            self.assertEqual(
                [r[k] for k in ("runner", "medic", "resource", "reached", "cast", "handed")],
                ["1", "2", "lay", "25", "617", "618"],
            )
