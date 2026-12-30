import copy
import subprocess
import tempfile
import unittest
from pathlib import Path

from strength.adventure import harbor_analysis as analysis
from strength.adventure import harbor_archive as archive
from strength.adventure import harbor_edition as edition
from strength.adventure import harbor_matching as match
from strength.adventure import harbor_receipts as audit
from strength.adventure import harbor_report as report
from strength.adventure import harbor_trials as trials
from strength.adventure import respite_verify
from strength.adventure.validation import encode


class Harbor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = report.verify()
        cls.manifest = report.load(report.PUBLIC)
        cls.earlier = archive.history()
        cls.rows = archive.restore(report.PUBLIC, cls.earlier)
        cls.selected = {}
        for r in cls.rows["Warlock"]:
            cls.selected.setdefault(r["label"], r)

    def test_legacy_and_current_programs(self):
        self.assertEqual(respite_verify.verify_day(), 1024)
        self.assertEqual(self.summary["matches"], {"repeated": 4192, "clock": 352})
        self.assertEqual(
            self.summary["records"], 6000 + 4464 + 4464 + 312 + 156 + 9000 + 260
        )
        self.assertFalse(self.summary["rankEligible"])
        self.assertEqual(self.summary["cross"]["measured"], 10800)
        self.assertNotEqual(self.manifest["replay"]["card"]["sha256"], edition.LEGACY)
        self.assertEqual(self.manifest["replay"]["card"], edition.check_inputs())
        self.assertEqual(self.summary["crew"]["four"]["positiveDelta"], 102)
        self.assertEqual(self.summary["crew"]["four"]["positiveStrictDelta"], 0)
        self.assertEqual(self.summary["crew"]["four-standard"]["positiveDelta"], 0)

    def test_at_or_after_dusk_can_finish_only_the_earlier_return(self):
        for key, primary, pressure in [
            ("normal", True, True),
            ("four", True, False),
            ("one-second", True, False),
            ("exact", False, False),
            ("at-hoard", False, False),
            ("before-install", True, True),
            ("exact-install", True, False),
            ("none-installed", False, False),
            ("one-installed", False, False),
            ("prior-handoff", True, False),
            ("split", True, False),
            ("split-at-sunset", True, False),
            ("village-handoff", True, False),
            ("unknown", None, None),
        ]:
            r = self.selected[key]
            self.assertIs(r["vane"], primary, key)
            self.assertIs(r["port"]["strict"], pressure, key)
        self.assertEqual(self.selected["four"]["installed"], [61754] * 2)
        self.assertEqual(self.selected["exact-install"]["installed"], [61200] * 2)
        split = self.selected["split-at-sunset"]["port"]["items"]
        self.assertEqual([t["by"] for t in split], ["cleric", "rogue"])
        self.assertEqual([t["departure"] for t in split], [61199] * 2)
        self.assertEqual(self.selected["at-hoard"]["port"]["items"][1]["taken"], 61190)

    def test_missing_or_fabricated_transfers(self):
        tests = [
            lambda x: x["port"]["items"][0].update(departure=61200),
            lambda x: x["port"]["items"][0].update(completed=54548),
            lambda x: x["port"]["items"][1]["custody"].pop(),
            lambda x: x["port"]["items"][1]["custody"][0].__setitem__(3, "B6-room"),
            lambda x: x["port"]["items"][0]["custody"][1].__setitem__(4, "wizard"),
            lambda x: x["port"]["items"][1].update(by="wizard"),
            lambda x: x["port"].update(strict=True),
            lambda x: x["port"].update(closed=61200),
            lambda x: x.update(vane=False),
        ]
        for edit in tests:
            r = copy.deepcopy(self.selected["four"])
            edit(r)
            with self.assertRaises(ValueError):
                audit.read_port(r)

    def test_independent_guide_numbers_and_known_failures(self):
        stats = self.summary["guide"]
        self.assertEqual(stats["prelude"], 4464)
        self.assertEqual(stats["before"]["differentRolls"], 282)
        self.assertEqual(stats["before"]["differentPending"], 272)
        self.assertEqual(
            stats["after"], {"pairs": 3576, "differentRolls": 0, "differentPending": 0}
        )
        self.assertEqual(self.summary["exact"]["contactGivenHidden"], "2/13")
        for d, n in match.face_controls():
            self.assertEqual(d, match.face(n, "cove", "Stealth", 1))
        pack = next(
            z
            for z in self.manifest["aligned"]["groups"]
            if z["placement"] == "original"
        )
        row = next(
            x
            for x in self.rows[pack["edition"]]
            if x["label"] == "regular" and x["team"]["rolls"]
        )
        bad = copy.deepcopy(row)
        bad["team"]["rolls"][0][2] = 1 + bad["team"]["rolls"][0][2] % 20
        with self.assertRaises(ValueError):
            analysis.replay_guide(bad)

    def test_distance_is_a_comparison_not_a_new_default(self):
        self.assertEqual(self.summary["placementChecks"], 468)
        self.assertGreater(analysis.distances("original", "B13-cover", "center")[1], 60)
        self.assertEqual(analysis.distances("original", "B13-cover", "square")[1], 50)
        self.assertEqual(
            analysis.distances("original", "B13-cover", "alternating")[1], 70
        )
        self.assertLess(analysis.distances("raised", "B13-stairs", "center")[1], 60)
        self.assertTrue(all(r["vane"] is None for r in self.rows["original-square"]))
        self.assertEqual(
            sum(r["vane"] is True for r in self.rows["original-square-screened"]), 11
        )

    def test_paid_invocation_is_optional(self):
        data = self.summary["optional"]
        for partner in ("Ref", "Bard"):
            chosen = "Visions of Distant Realms/"
            ordinary = "Gift of the Protectors/"
            for tag in ("regular", "no-rest", "no-note"):
                a = data[chosen + tag + "/" + partner]
                self.assertEqual(
                    (a["cases"], a["pending"], a["pactSlots"], a["complete"]),
                    (13, 2, 22, 11),
                )
                self.assertEqual(data[ordinary + tag + "/" + partner]["cast"], 0)
            self.assertEqual(data[chosen + "no-pouch/" + partner]["cast"], 0)
            self.assertEqual(data[chosen + "sealed/" + partner]["cast"], 11)
            self.assertEqual(data[chosen + "sealed/" + partner]["pactSlots"], 0)

    def test_cold_live_return_and_no_extra_actions(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            editions = edition.build(root)
            for arm, folder in editions.items():
                self.assertEqual(
                    folder.name, self.manifest["replay"]["versions"][arm]["edition"]
                )
                labels = [
                    "four",
                    "exact",
                    "at-hoard",
                    "split-at-sunset",
                    "village-handoff",
                    "one-installed",
                    "exact-install",
                ]
                subset = [
                    next(q for q in trials.individual() if q["label"] == k)
                    for k in labels
                ]
                made = trials.runner.jobs(
                    [*trials.runner.NODE, str(folder / "verify.mjs"), str(folder)],
                    subset,
                    1,
                    2,
                )
                for r in made:
                    self.assertEqual(
                        r,
                        next(
                            e
                            for e in self.rows[arm]
                            if e["label"] == r["label"] and e["seed"] == r["seed"]
                        ),
                    )
            subprocess.run(
                [
                    *trials.runner.NODE,
                    str(Path(__file__).with_name("harbor_return.mjs")),
                    str(editions["Warlock"]),
                    encode(subset[0]).decode(),
                ],
                check=True,
                timeout=90,
            )
