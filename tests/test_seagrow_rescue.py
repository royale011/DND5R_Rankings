"""Current 1B diagnostics, separate from both the published score and historical B6."""

import csv
import unittest
from collections import Counter
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

from strength.adventure import seagrow_rescue as sim
from strength.adventure import seagrow_rescue_report as report
from strength.adventure.departure.routine_runner import load
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/seagrow-rescue-20261218"


def read(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Withdrawal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets = [load(d / "trials.json.gz") for d in (DATA, DATA / "repeat")]
        cls.rows, cls.other = [p["rows"] for p in cls.packets]

    def test_derived_editions_and_team_qualification(self):
        self.assertEqual(self.packets[0]["paths"], self.packets[1]["paths"])
        self.assertFalse(any(p["rankEligible"] for p in self.packets))
        self.assertEqual(sim.rules(), self.packets[0]["rules"])
        self.assertEqual(len(self.rows), 12032)
        self.assertEqual(len(self.other), 2560)
        self.assertTrue({r["seed"] for r in self.rows}.isdisjoint(r["seed"] for r in self.other))
        self.assertEqual({x["condition"] for x in self.other}, {"primary"})
        self.assertEqual(
            Counter((x["key"], x["response"]) for x in self.rows if x["condition"] == "primary"),
            Counter({(k, r): 512 if k == "reference" else 1024 for k in sim.ROLES for r in sim.MODES}),
        )
        self.assertTrue(all(not r["armor"] for r in self.rows if r["key"] == "reference"))
        self.assertTrue(any(r["refBow"] and r["refBlade"] for r in self.rows if r["key"] == "reference"))

    def test_exact_reconstruction(self):
        with TemporaryDirectory() as td:
            for i, (folder, packet) in enumerate(zip((DATA, DATA / "repeat"), self.packets)):
                dest = Path(td) / str(i)
                result = report.export(dest, packet)
                self.assertEqual(result["seedCount"], (128, 32)[i])
                self.assertFalse(result["rankEligible"] or result["scoresWritten"])
                for name in [*result["files"], "report.json"]:
                    self.assertEqual((dest / name).read_bytes(), (folder / name).read_bytes(), name)
                # Rescue is a separate follow-up with its own source and eligibility checks.
                inventory = dict(result["files"])
                if folder == DATA:
                    inventory["optional.csv"] = load(DATA / "optional.json.gz")["summary"]
                    from strength.adventure import seagrow_exposure as exposure

                    extra = Path(td) / "exposure.csv"
                    exposure.write(extra)
                    inventory[extra.name] = sha(extra.read_bytes())
                self.assertEqual(inventory, {p.name: sha(p.read_bytes()) for p in folder.glob("*.csv")})

    def test_declared_actions_and_actual_handoffs(self):
        for rows in (self.rows, self.other):
            self.assertTrue(all(r["verified"] for r in rows))
            self.assertTrue(any(r["safe"] and r["active"] and r["hauled"] for r in rows))
            self.assertTrue(any(not r["safe"] and r["hauled"] for r in rows))
            self.assertTrue(any(r["safe"] and r["returned"] for r in rows))
            self.assertTrue(any(r["status"] == "AAAA" and r["woke"] for r in rows))
            for r in rows:
                self.assertEqual(r["status"].count("D"), r["endState"].count("D"))
                if r["received"] is not None:
                    self.assertEqual((r["received"], r["pressure"]), (64800, 0))
                    self.assertEqual(r["delivered"], 94824)
                if r["condition"] == "room":
                    self.assertFalse(r["snake"])
                if r["released"] and not r["snakeStops"]:
                    self.assertNotIn("fire-snake", r["active"])
                for carrier, patient, cost in r["tows"]:
                    self.assertNotEqual(carrier, patient)
                    self.assertGreater(cost, 0)
                    self.assertLessEqual(cost, 90)
                if r["safe"]:
                    self.assertTrue(all(v in "DA" for v in r["status"]))
                    self.assertGreater(r["status"].count("A"), 0)

    def test_survival_and_ordinary_control_checked_independently(self):
        for d, rows in zip((DATA, DATA / "repeat"), (self.rows, self.other)):
            cells = read(d / "margins.csv")
            for candidate in ("regular", "translation"):
                for mode in sim.MODES:
                    (z,) = [
                        c
                        for c in cells
                        if c["role"] == candidate
                        and c["condition"] == "primary"
                        and c["slice"] == "both"
                        and c["mode"] == mode
                    ]
                    arms = [
                        [
                            x
                            for x in rows
                            if x["key"] == k and x["condition"] == "primary" and x["response"] == mode
                        ]
                        for k in (candidate, "reference")
                    ]
                    self.assertEqual(len(arms[0]), 2 * len(arms[1]))
                    self.assertEqual(len(arms[1]), int(z["uniqueRef"]))
                    for k, sub in [("self", slice(0, 1)), ("allies", slice(1, 4)), ("survival", slice(0, 4))]:
                        hi, lo = [], []
                        for group in arms:
                            live = [x["status"][sub] for x in group]
                            hi.append(100 * fmean(1 - y.count("D") / len(y) for y in live))
                            lo.append(100 * fmean(y.count("A") / len(y) for y in live))
                        self.assertAlmostEqual(hi[0] - hi[1], float(z[k + "Gain"]))
                        self.assertAlmostEqual(lo[0] - hi[1], float(z[k + "Floor"]))
                        self.assertAlmostEqual(hi[0] - lo[1], float(z[k + "Ceiling"]))
                    seat, allies = map(float, (z["selfGain"], z["alliesGain"]))
                    self.assertAlmostEqual((seat + 3 * allies) / 4, float(z["survivalGain"]))
                    matched = [
                        r for r in read(d / "seeds.csv") if r["mode"] == mode and r["role"] == candidate
                    ]
                    self.assertAlmostEqual(fmean(float(x["life"]) for x in matched), float(z["survivalGain"]))
                    self.assertAlmostEqual(fmean(float(x["gift"]) for x in matched), float(z["giftGain"]))

    def test_no_score_from_partial_or_misaligned_runs(self):
        a = next(r for r in self.rows if r["safe"] and r["held"])
        for patch in (
            dict(verified=False),
            dict(received=None),
            dict(delivered=None),
            dict(held=[]),
            dict(pressure=32.5),
        ):
            with self.assertRaises(ValueError):
                report.check({**a, **patch})
        partial = next(r for r in self.rows if r["safe"] and r["active"] and not r["snakeStops"])
        with self.assertRaises(ValueError):
            report.check({**partial, "active": ["fire-snake"]})
        for altered in (
            self.other[1:],
            self.other[:-1] + [self.other[0]],
            [dict(self.other[0], seed=-5), *self.other[1:]],
            [dict(self.other[0], prefix="invented"), *self.other[1:]],
        ):
            with self.assertRaises(ValueError):
                report.verify(altered, repeat=True)

    def test_gift_before_any_return_observation(self):
        x = next(r for r in self.rows if r["status"] == "AAAA" and r["safe"])
        partial = dict(
            x, safe=False, received=64800, delivered=None, clock=64800, positions=["b5"] * 4, status="UUUU"
        )
        report.check(partial)
        single = report.summarize([partial], {})
        self.assertEqual((single["gifts"], single["handedToTarak"], single["allHome"]), (1, 0, 0))
        self.assertEqual((single["survivalLow"], single["survivalHigh"]), (0, 100))
        with self.assertRaises(ValueError):
            report.check(dict(partial, received=10))

    def test_receipt_scope_does_not_require_all_enemies_defeated(self):
        counter = Counter((r["key"], r["safe"]) for r in self.rows if r["response"] == "clear")
        self.assertEqual(counter["regular", True], 222)
        self.assertEqual(counter["translation", True], 129)
        self.assertFalse(any(r["safe"] and r["active"] for r in self.rows if r["response"] == "clear"))
        self.assertTrue(any(r["safe"] and r["active"] and r["snake"] for r in self.rows))
        self.assertTrue(any(r["status"] == "DDDD" and r["opened"] is not None for r in self.rows))

    def test_optional_aid_replays_only_after_everyone_is_down(self):
        from strength.adventure import seagrow_optional as aid

        rows = load(DATA / "optional.json.gz")
        self.assertFalse(rows["rankEligible"])
        cases, sources = aid.cohorts()
        self.assertEqual(cases, rows["cases"])
        self.assertEqual(sources, rows["inputs"])
        self.assertEqual(sha(aid.script()), rows["script"])
        self.assertEqual(sha((aid.HERE / "seagrow_optional.py").read_bytes()), rows["producer"])
        self.assertEqual(sha((DATA / "optional.csv").read_bytes()), rows["summary"])
        detail = aid.inspect(cases, rows["results"])
        self.assertEqual([{k: str(v) for k, v in r.items()} for r in detail], read(DATA / "optional.csv"))
        self.assertEqual(len(detail), 190)
        self.assertEqual(len(rows["results"]), 384)
        pull = [r for r in detail if r["mode"] == "pull" and r["group"] == "primary"]
        self.assertEqual((len(pull), sum(x["liveSnake"] for x in pull)), (28, 15))
        forged = [dict(r, observed=32.5) if r["mode"] == "stay" else r for r in rows["results"]]
        with self.assertRaises(ValueError):
            aid.inspect(cases, forged)

    def test_remaining_threats_and_unresolved_margins(self):
        from strength.adventure import seagrow_exposure as exposure

        with TemporaryDirectory() as td:
            path = Path(td) / "exposure.csv"
            exposure.write(path)
            self.assertEqual(path.read_bytes(), (DATA / "exposure.csv").read_bytes())
        for r in read(DATA / "exposure.csv"):
            self.assertEqual(int(r["gift"]) + int(r["dead"]) + int(r["pending"]), int(r["n"]))
            self.assertEqual(int(r["serpent"]) + int(r["drakes"]), int(r["pending"]))
            self.assertEqual(int(r["n"]), 2 * int(r["ref_n"]))
            if r["mode"] == "pull" and r["batch"] == "0":
                self.assertGreater(float(r["drakesFloor"]), 0)
                self.assertLess(float(r["serpentFloor"]), 0)
                self.assertGreater(float(r["serpentCeiling"]), 0)
                self.assertAlmostEqual(
                    float(r["confirmedGap"]), 100 * (int(r["gift"]) - 2 * int(r["ref_gift"])) / int(r["n"])
                )
