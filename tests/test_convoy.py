import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from strength import convoy_view
from strength.adventure import convoy_balance as balance
from strength.adventure import convoy_inputs as info
from strength.adventure import convoy_policy as policy
from strength.adventure import convoy_report as report
from strength.adventure.chapter_trials import save
from strength.adventure.convoy_changes import opportunity


class LocalChoice(unittest.TestCase):
    def setUp(self):
        self.team = (
            policy.Member("wizard", 8, 8, 1, False, 1, 1, 12, -1, 4, 3, True),
            policy.Member("cleric", 10, 10, 1, True, 0, 2, 17, 2, 2, 5, False),
            policy.Member("warlock", 10, 10, 1, False, 0, 1, 13, 5, 2, 3, False),
            policy.Member("rogue", 10, 10, 1, False, 10, 0, 14, 2, 7, 3, False),
        )
        self.fork = policy.Fork(3800, False, True, False, self.team)

    def test_real_clue_changes_coverage(self):
        self.assertEqual(policy.decide(self.fork, "pursue")[0], "warlock")
        self.assertEqual(policy.decide(replace(self.fork, location=True), "pursue")[0], "wizard")
        self.assertEqual(policy.decide(replace(self.fork, location=True), "pursue", "noReport")[0], "warlock")
        self.assertEqual(policy.decide(replace(self.fork, trail=False), "pursue"), ("pursue", "noLead"))
        self.assertEqual(policy.decide(replace(self.fork, at=6478), "pursue"), ("pursue", "late"))
        self.assertNotEqual(policy.decide(replace(self.fork, at=6477), "pursue")[0], "pursue")

    def test_change_driver_without_future_score(self):
        state = replace(self.fork, people=tuple(reversed(self.team)))
        self.assertEqual(policy.decide(state, "pursue"), policy.decide(self.fork, "pursue"))
        crew = list(self.team)
        crew[2] = replace(crew[2], hp=2)
        self.assertEqual(policy.decide(replace(state, people=tuple(crew)), "regroup"), ("regroup", "unready"))
        crew[2] = replace(crew[2], hp=5)
        state = replace(state, people=tuple(crew), guide=True)
        self.assertEqual(policy.decide(state, "regroup", "window")[0], "warlock")
        self.assertEqual(policy.decide(state, "pursue", "window")[0], "pursue")
        self.assertEqual(policy.decide(replace(state, guide=False), "regroup", "window")[0], "regroup")
        self.assertEqual(policy.decide(replace(state, guide=False), "regroup", "injury")[0], "warlock")

    def test_no_healer_no_decision_by_recovery(self):
        # No later ledger was supplied. This path must not request one.
        pre = {"phase": "road", "members": [{"able": True, "word": None, "hp": 4, "max": 8, "kit": 0}] * 4}
        self.assertEqual(
            set(info.decisions({"won": True, "pre": pre}, {}).values()), {("deliver", "restFirst")}
        )
        self.assertEqual(set(info.decisions({"won": False}, {}).values()), {("lost", "road")})
        crew = tuple(replace(v, heal=False, slots=0) for v in self.team)
        self.assertEqual(policy.candidates(replace(self.fork, people=crew), "bold"), {})
        self.assertNotIn("cleric", policy.candidates(self.fork, "regular"))

    def test_support_timing_is_not_another_rescue(self):
        r = {
            "receipt": 18900,
            "plan": "wizard",
            "cargo": 1,
            "entered": 9800,
            "released": 14500,
            "returned": 86400,
            "escort": 1,
            "atStop": 2,
            "stopped": 86400,
        }
        times = opportunity(r, r)
        self.assertEqual((times["atFork"], times["atApproach"]), (86400, 92400))
        self.assertEqual(times["noRestApproach"], 39300)
        self.assertEqual(times["homeBefore"], 1)
        with self.assertRaises(ValueError):
            opportunity(dict(r, plan="deliver"), r)


def read(name):
    return report.read(report.PUBLIC / name)


def numbers(r, strings):
    return {k: v if k in strings else (int(v) if v else None) for k, v in r.items()}


class ConvoyData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        common = {"source", "grid", "side"}
        cls.outcomes = [
            numbers(r, common | {"model", "plan", "execution", "leader", "reason"})
            for r in read("observations.csv.gz")
        ]
        labels = {key for k in policy.MODES for key in (k, k + "Reason")}
        cls.decisions = [numbers(r, common | labels | {"snapshot"}) for r in read("decisions.csv.gz")]
        cls.originals = [numbers(r, common | {"trace", "baseStatus"}) for r in read("original.csv.gz")]

    def test_public_reconstruction(self):
        groups = report.tables(self.outcomes, self.decisions, self.originals, self.meta["primary"])
        with tempfile.TemporaryDirectory() as temp:
            for k, v in groups.items():
                name = k + ".csv" + (".gz" if k == "windows" else "")
                save(Path(temp), k, v, compress=k == "windows")
                self.assertEqual(report.read(Path(temp) / name), read(name), k)

    def test_grounded_exposure(self):
        self.assertEqual(len(self.outcomes), 16384)
        self.assertEqual(Counter(x["model"] for x in self.outcomes), dict.fromkeys(info.PEOPLE, 4096))
        self.assertEqual(self.meta["primary"], "square")
        self.assertFalse(any(k["quarantined"] for k in self.meta["geometry"].values()))
        self.assertFalse(self.meta["scoresWritten"])
        self.assertFalse(self.meta["rankEligible"])
        for x in self.outcomes:
            if x["plan"] == "lost":
                self.assertIsNone(x["receipt"])
                self.assertEqual(x["total"], 0)
            else:
                self.assertGreaterEqual(x["receipt"] - x["departure"], 4 * 3600 - 60 + 600)
                self.assertEqual(x["cargo"], 1)
                self.assertGreaterEqual(x["safe"], 1)
                self.assertNotEqual(x["plan"], x["leader"])
            if x["escort"]:
                self.assertTrue(x["released"] <= x["returned"] < 72 * 3600)
                self.assertGreaterEqual(x["safe"], 2)

    def test_bad_panel(self):
        with self.assertRaises(ValueError):
            balance.index(self.outcomes[:-1], self.decisions)
        with self.assertRaises(ValueError):
            balance.index(self.outcomes + [self.outcomes[0]], self.decisions)
        with self.assertRaises(ValueError):
            balance.index(self.outcomes, self.decisions[:-1])
        with self.assertRaises(ValueError):
            balance.index([dict(self.outcomes[0], total=7), *self.outcomes[1:]], self.decisions)

    def test_recover_policies_from_only_visible_facts(self):
        sheets = {(r["side"], int(r["level"]), r["member"]): r for r in read("profiles.csv")}
        for row in self.decisions:
            if not row["observedAt"]:
                self.assertTrue(all(row[k] == ("deliver" if row["won"] else "lost") for k in policy.MODES))
                continue
            members = []
            for who in info.PEOPLE:
                sh = sheets[row["side"], row["level"], who]
                slots = row[who + "_slots"]
                members.append(
                    policy.Member(
                        who,
                        row[who + "_hp"],
                        int(sh["hp"]),
                        row[who + "_hd"],
                        bool(row[who + "_heal"]),
                        row[who + "_kit"],
                        slots,
                        int(sh["armor"]),
                        int(sh["persuasion"]),
                        int(sh["stealth"]),
                        int(sh["perception"]),
                        bool(slots and sh["missile"] == "True"),
                    )
                )
            state = policy.Fork(
                row["observedAt"],
                bool(row["located"]),
                bool(row["trail"]),
                bool(row["guide"]),
                tuple(members),
            )
            for k in policy.MODES:
                self.assertEqual(policy.decide(state, row["noSplit"], k), (row[k], row[k + "Reason"]))

    def test_paired_impact(self):
        for r in read("transitions.csv"):
            if r["before"] == "pursue":
                self.assertEqual(sum(int(r[k]) for k in ("othersSafe", "othersDeath", "othersUnclear")), 0)
            self.assertEqual(
                int(r["after_escort"]) - int(r["before_escort"]), int(r["newEscort"]) - int(r["lostEscort"])
            )
        for r in read("roles.csv"):
            self.assertEqual(2 * int(r["actual"]), int(r["seat2"]) + int(r["decision2"]))
        window = read("windows.csv.gz")
        self.assertTrue(all(int(v["missedH6"]) and int(v["receipt"]) <= 21600 for v in window))
        self.assertEqual({v["driver"] for v in window}, {"wizard", "warlock", "rogue"})

    def test_disjoint_openings(self):
        rows = read("portions.csv")
        for r in read("paired.csv"):
            if r["model"] != "regular" or r["part"] != "all":
                continue
            parts = [v for v in rows if all(r[k] == v[k] for k in ("level", "grid", "source"))]
            self.assertEqual(sum(int(v["n"]) for v in parts), 256)
            self.assertEqual(sum(int(v["regular"]) for v in parts) * 25 / 256, float(r["net"]))
            self.assertEqual(sum(int(v["n"]) for v in parts if v["group"] == "both"), int(r["bothSplit"]))
            for v in parts:
                if v["group"] == "neither":
                    self.assertEqual(int(v["swing"]), 0)

    def test_agreement_comparison_has_no_missing_casualties(self):
        # The person who was driving in one arm would have gone into the cave
        # in the other. The trio result must remove just that person.
        subset = next(
            r
            for r in read("transitions.csv")
            if r["source"] == "repeat"
            and r["level"] == "2"
            and r["side"] == "full"
            and r["grid"] == "square"
            and r["model"] == "regular"
            and r["before"] == "pursue"
        )
        self.assertEqual(
            tuple(int(subset[k]) for k in ("n", "othersSafe", "othersDeath", "othersUnclear")),
            (221, -226, 131, 95),
        )
        for x in read("windows.csv.gz"):
            if int(x["nobodyStanding"]):
                self.assertLess(int(x["stop"]), int(x["noRestApproach"]))

    def test_slot_experiment_is_isolated(self):
        from strength.adventure import convoy_slots as what

        self.assertFalse(what.public()["rankEligible"])
        rows = read("spell-use.csv.gz")
        groups = {}
        for r in rows:
            k = r["source"], r["level"], r["grid"], r["seed"]
            groups.setdefault(k, {})[r["mode"]] = r
            self.assertEqual(int(r["charged"]) + int(r["empty"]) + int(r["deadAtDoor"]), int(r["reached"]))
        self.assertEqual(len(groups), 2048)
        for a in groups.values():
            self.assertEqual(set(a), {"ordinary", "save", "pact"})
            self.assertEqual(len({r["cargo"] for r in a.values()}), 1)
            self.assertEqual(int(a["pact"]["innerMissile"]), 0)
            self.assertEqual(int(a["save"]["armor"]), 0)
            if a["save"]["held"] == "0":
                self.assertEqual(a["ordinary"]["execution"], a["save"]["execution"])
        for total in read("spell-check.csv"):
            match = [x for x in rows if all(x[k] == total[k] for k in ("source", "level", "grid", "mode"))]
            self.assertEqual(int(total["n"]), len(match))
            for label in (
                "escort",
                "open",
                "firstMissile",
                "innerMissile",
                "charged",
                "empty",
                "reached",
                "safe",
                "dead",
            ):
                self.assertEqual(int(total[label]), sum(int(v[label]) for v in match))

    def test_view_and_reversal(self):
        self.assertEqual(convoy_view.PAGE.read_bytes(), convoy_view.render())
        self.assertIn('href="convoy.html"', (convoy_view.PAGE.parent / "priorities.html").read_text())
        stats = convoy_view.model()["cells"]["repeat/square/1/all"]
        self.assertLess(stats["noSplit"]["net"], 0)
        self.assertGreater(stats["regular"]["net"], 0)
        self.assertGreater(stats["regular"]["different"], 0)
        self.assertLess(stats["regular"]["low"], 0)
        self.assertGreater(stats["regular"]["high"], 0)
