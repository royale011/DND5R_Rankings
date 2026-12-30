"""Rebuild the offline comparisons with no access to scratch directories."""

import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength import fork_view as ui
from strength.adventure import fork_audit as audit
from strength.adventure import fork_controls as control
from strength.adventure import fork_report as report
from strength.adventure import fork_tables as tab
from strength.adventure.chapter_trials import save


def table(name):
    return report.read(report.PUBLIC / name)


def raw(name):
    def parse(k, v):
        if v == "":
            return None
        if v.isdecimal() and k not in ("diedBy", "basis", "trace"):
            return int(v)
        return v

    return [{k: parse(k, v) for k, v in row.items()} for row in table(name + ".csv.gz")]


def cell(data, **filters):
    (r,) = [row for row in data if all(row[k] == str(v) for k, v in filters.items())]
    return r


class Fork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.days, cls.extra, cls.controls = [raw(name) for name in ("days", "breaks", "stock")]
        cls.summary = table("summary.csv")

    def test_no_private_or_formal_results(self):
        self.assertFalse(self.meta["scoresWritten"] or self.meta["rankEligible"])
        self.assertEqual(self.meta["primary"], "square")
        self.assertTrue(all(not r["quarantined"] for r in self.meta["geometry"].values()))
        self.assertEqual(set(self.meta["sources"]), {"warlock", "long", "short", "death", "wizard", "stable"})

    def test_fixed_roads(self):
        grouped = defaultdict(set)
        for row in self.days:
            idx = tab.uid(row)[:-1]
            self.assertNotIn(row["face"], grouped[idx])
            grouped[idx].add(row["face"])
        self.assertEqual(len(grouped), 3348)
        self.assertEqual(sum(1 for s in grouped.values() if len(s) == 4), 202)
        self.assertTrue(all(s in ({0}, {1, 2, 3, 4}) for s in grouped.values()))
        sample = next(i for i, r in enumerate(self.days) if r["face"] == 4)
        with self.assertRaises(ValueError):
            tab.groups(self.days[:sample] + self.days[sample + 1 :], [])

    def test_recovery_keeps_the_original_charge(self):
        base = {tab.uid(r): r for r in self.days}
        for r in self.extra:
            self.assertEqual(base[tab.uid(r)]["trace"], r["basis"])
            self.assertEqual(base[tab.uid(r)]["postAt"], r["postAt"])
            self.assertIsNotNone(r["light"])
            if not r["camp"]:
                self.assertEqual((r["slot"], r["pact"], r["dice"]), (0, 0, 0))
        self.assertEqual(sum(r["camp"] for r in self.extra), 2482)
        self.assertEqual(sum(r["slot"] for r in self.extra if r["side"] == "ref"), 0)

    def test_confirmed_only(self):
        for r in self.days + self.extra + self.controls:
            self.assertEqual(r["scores"], 75 * r["cargo"] + 25 * r["hostage"])
            self.assertEqual(4, r["village"] + r["deaths"] + r["unknown"])
            self.assertEqual(r["village"], r["subject"] + r["partners"])
            self.assertEqual(r["life"].count("D"), r["deaths"])
            self.assertEqual(r["all"], int(r["life"] == "VVVV"))
            self.assertEqual(r["together"], r["hostage"] * r["all"])
            self.assertEqual(sum(x != "-" for x in r["diedBy"]), r["deaths"])
            if r["hostage"]:
                self.assertTrue(r["den"] and r["guideAt"] <= r["cut"] <= audit.END)
                self.assertIn("V", r["life"])
            if r["status"] == "return":
                self.assertFalse(r["hostage"])
            if r["cargo"]:
                self.assertTrue(r["cargoAt"] <= audit.END)

    def test_missed_meeting(self):
        who = [r for r in self.days if r["alone"]]
        self.assertEqual(Counter(r["status"] for r in who), {"back": 54, "down": 250, "post-limit": 4})
        for r in who:
            self.assertEqual(r["returnTime"], 24 * 3600)
            self.assertTrue(r["cargoAt"] < r["returnTime"] and not r["rejoined"])
            j = audit.PEOPLE.index(r["driver"])
            self.assertEqual((r["lastZone"].split()[j], r["life"][j]), ("junction", "?"))
        self.assertEqual(
            [(r["seed"], r["life"]) for r in self.days if r["lostLater"]], [(116221011, "DDDD")] * 2
        )

    def test_real_decisions_and_coverage(self):
        changed = [r for r in self.days if r["prior_status"] == "post-limit" and r["status"] != "post-limit"]
        self.assertEqual(len(changed), 37)
        self.assertTrue(all(r["postExit"] == "tend" for r in changed))
        first = next(
            r for r in changed if r["case"] == "scout" and r["arm"] == "split" and r["seed"] == 119221012
        )
        self.assertEqual(first["status"], "chief")
        self.assertFalse(first["hostage"])
        for row in self.summary + table("paired.csv"):
            denom = int(row["n"])
            self.assertEqual(F(row["gap"]), F(row["freight"]) + F(row["rescue"]))
            self.assertEqual(F(row["gap"]), F(row["fullScore"]) - F(row["refScore"]))
            self.assertTrue(F(row["lower"]) <= F(row["gap"]) <= F(row["upper"]))
            for who in ("full", "ref"):
                self.assertEqual(denom, sum(F(row[who + "_end_" + k]) for k in tab.OUTCOMES))
                self.assertEqual(
                    4 * denom, sum(F(row[who + "_" + k]) for k in ("deaths", "village", "unknown"))
                )

    def test_survival_transitions(self):
        for t in table("transitions.csv") + table("tracking.csv"):
            flows = [u + v for u in "VDU" for v in "VDU"]
            self.assertEqual(256, sum(F(t[k]) for k in flows))
            self.assertEqual(64, sum(F(t["own" + k]) for k in flows))
            change = F(t["deathsGain"]) - F(t["deathsLoss"])
            self.assertEqual(change, F(t["VD"]) + F(t["UD"]) - F(t["DV"]) - F(t["DU"]))
            self.assertEqual(
                change, sum(F(t[k]) for k in ("bothReached", "laterOnly", "earlierOnly", "neither"))
            )

    def test_opposite_score_change_is_explained(self):
        k = {"level": 2, "grid": "square", "case": "scout", "condition": "continue", "die": "mean"}
        old = cell(self.summary, **k, policy="split")
        alt = cell(self.summary, **k, policy="together")
        self.assertEqual((old["full_cargo"], old["ref_cargo"]), ("59", "59"))
        self.assertEqual((alt["full_cargo"], alt["ref_cargo"]), ("64", "63"))
        self.assertGreater(F(alt["fullScore"]), F(old["fullScore"]))
        self.assertLess(F(alt["gap"]), F(old["gap"]))
        self.assertEqual(
            cell(table("contrasts.csv"), **k, policy="together", test="policy", source="both")["direction"],
            "opposite-up",
        )

    def test_rest_choice_costs(self):
        for r in self.controls:
            if r["control"] == "night":
                self.assertGreaterEqual(r["atWest"], r["onRoad"] + 8 * 3600 + 6000)
            if r["control"] in ("slot", "both"):
                self.assertEqual(r["slot"], 0)
            if r["control"] in ("hd", "both"):
                self.assertEqual(r["dice"], 0)
            if r["control"] in ("keep", "threat"):
                self.assertEqual(r["side"], "full")
                self.assertLessEqual(r["held"], r["check"])
        row = cell(table("intervention.csv"), control="night", level=1, grid="square")
        self.assertEqual((row["full_hostage"], row["ref_hostage"]), ("3", "3"))

    def test_no_free_warning(self):
        values = raw("checks")
        self.assertEqual(len(values), 800)
        for r in values:
            self.assertEqual(r["reportAt"] - r["start"], 210)
            self.assertEqual(r["start"], (11 if r["arm"] == "split" else 35) * 3600)
            if r["repeated"] or not r["chief"]:
                self.assertEqual(r["previous"], r["hostage"])
                self.assertEqual(r["before"], r["life"])
        for r in table("watch.csv"):
            for side in ("full", "ref"):
                self.assertEqual(
                    F(r[side + "_hostage"]) - F(r["old_" + side + "_hostage"]),
                    F(r[side + "Gain"]) - F(r[side + "Loss"]),
                )
            self.assertEqual(r["freight"], r["old_freight"])

    def test_public_rebuild(self):
        data = tab.tables(self.days, self.extra)
        data["watch"] = report.patrol.results(self.days, self.controls, raw("checks"))
        data["intervention"], data["tracking"] = control.panels(self.days, self.extra, self.controls)
        with tempfile.TemporaryDirectory() as tmp:
            for name, rows in data.items():
                save(Path(tmp), name, rows, compress=name == "matched")
                filename = name + ".csv" + (".gz" if name == "matched" else "")
                self.assertEqual(report.read(Path(tmp) / filename), table(filename), name)
        self.assertEqual(ui.PAGE.read_bytes(), ui.render())
