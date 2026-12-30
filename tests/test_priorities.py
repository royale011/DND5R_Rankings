import tempfile
import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength import priorities_view as page
from strength.adventure import grid_policy as grid
from strength.adventure import plague_edition
from strength.adventure import priority_audit as a
from strength.adventure import priority_balance as p
from strength.adventure import priority_report as report
from strength.adventure.chapter_trials import save


def parse(name):
    return report.read(report.PUBLIC / name)


def casts(r):
    strings = ("grid", "model", "plan", "side", "reason", "execution")
    return {k: (v if k in strings else int(v)) for k, v in r.items()}


class PriorityTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.repeat = [casts(r) for r in parse("repeat.csv.gz")]
        cls.old = list(a.archived())

    def test_every_old_and_new_record_rebuilds_tables(self):
        ends = {
            r["execution"]: {k: v for k, v in casts(r).items() if k != "execution"}
            for r in parse("stops.csv.gz")
        }
        self.assertEqual(len(ends), 8449)
        with tempfile.TemporaryDirectory() as folder:
            for k, rows in report.tables(self.repeat, ends, self.meta["primary"]).items():
                save(Path(folder), k, rows)
                self.assertEqual(
                    (Path(folder) / (k + ".csv")).read_bytes(), (report.PUBLIC / (k + ".csv")).read_bytes(), k
                )

    def test_fixed_seeds_and_order_identity(self):
        self.assertIs(self.meta["rankEligible"], False)
        self.assertIs(self.meta["scoresWritten"], False)
        self.assertEqual(self.meta["primary"], "square")
        self.assertFalse(any(z["quarantined"] for z in self.meta["geometry"].values()))
        old = {r["seed"] for r in self.old}
        new = {r["seed"] for r in self.repeat}
        self.assertEqual((len(old), len(new), len(old & new)), (256, 256, 0))
        for side in a.SIDES:
            x, y = [a.runs.questions(side, k) for k in a.runs.ORDERS]
            self.assertEqual(len(x), 1024)
            for before, after in zip(x, y, strict=True):
                self.assertEqual(before["freight"]["order"], "deliver")
                self.assertEqual(after["freight"]["order"], "pursue")
                self.assertEqual(before, a.j.run.query(after, "deliver"))

    def test_shared_budget_no_tactical_votes(self):
        actual = p.allocation()
        self.assertEqual(actual, p.allocation("censer"))
        self.assertEqual(len(actual), 53)
        self.assertEqual([r["day"] for r in actual if r["unchanged"] == "0"], ["1A"])
        for t in range(1, 5):
            rows = [r for r in actual if r["tier"] == t]
            self.assertEqual(sum(sum(F(r[k]) for k in (*p.ORDERS, "unchanged")) for r in rows), 1)
        self.assertEqual([actual[0][k] for k in p.ORDERS], ["1/32", "1/32"])
        self.assertEqual(p.MIX, {"deliver": F(1, 2), "pursue": F(1, 2)})
        self.assertFalse(any(x["day"] == "1A" and x["level"] == 2 for x in actual))

    def test_alias_and_missing_partner(self):
        base = p.panels("repeat", self.repeat)
        duplicate = list(reversed(self.repeat)) + self.repeat[:100]
        self.assertEqual(p.panels("repeat", duplicate), base)
        r = next(
            x for x in self.repeat if x["model"] == "pursue" and x["side"] == "ref" and x["plan"] == "lost"
        )
        for bad in (
            [x for x in self.repeat if x is not r],
            [*self.repeat, dict(r, execution="conflict")],
            [*self.repeat, dict(r, model="shorter")],
        ):
            with self.assertRaises(ValueError):
                p.index(bad, "repeat")
        with self.assertRaises(ValueError):
            p.check(dict(r, total=1))
        with self.assertRaises(ValueError):
            p.check(dict(r, cargo=1, cargoUnknown=1, total=3))

    def test_neutrality_at_every_ratio(self):
        arms = {"deliver": {"net": -5}, "pursue": {"net": 7}}
        self.assertEqual(p.combine(arms), {"net": 1})
        self.assertEqual(p.combine(arms, F(5, 12)), {"net": 0})
        self.assertEqual(p.combine(arms, F(0)), arms["deliver"])
        self.assertEqual(p.combine(arms, F(1)), arms["pursue"])
        for extra in ("camp", "regular-unknown", "unled"):
            with self.assertRaises(ValueError):
                p.combine({**arms, extra: arms["deliver"]})
        for fraction in (0.5, F(-1, 3), F(101, 100)):
            with self.assertRaises(ValueError):
                p.combine(arms, fraction)
        with self.assertRaises(ValueError):
            p.combine({"deliver": arms["deliver"]})

    def test_counterfactual_and_autonomous_results(self):
        data = page.model()["groups"]
        for source, lv, ruler, part in product(
            ("archive", "repeat"), "12", grid.MODES, ("first", "second", "all")
        ):
            r = data[f"{source}/{lv}/{ruler}/{part}"]
            d, h, t, z = (r[k] for k in ("deliver", "pursue", "equal", "stress"))
            self.assertEqual(z["n"], 256 if part == "all" else 128)
            self.assertEqual(z["roadCases"] + z["bothCases"], z["n"])
            self.assertEqual(z["choice"] + z["common"], z["autonomous"])
            self.assertEqual(z["rescue50"], t["net"])
            for k in ("full", "ref", "cargo", "escort", "net", "low", "high"):
                self.assertEqual(t[k], (d[k] + h[k]) / 2)
            self.assertEqual(t["net"], t["cargo"] + t["escort"])
            self.assertEqual(t["net"], t["road"] + t["both"])
            self.assertGreater(min(d["net"], h["net"]), 0)
            self.assertLess(t["low"], 0)
            self.assertGreater(t["high"], 0)
            for i in (0, 25, 50, 75, 100):
                self.assertEqual(z["rescue" + str(i)], ((100 - i) * d["net"] + i * h["net"]) / 100)
        old = data["archive/1/square/all"]
        self.assertEqual(old["equal"]["net"], 9.521484375)
        self.assertEqual(old["stress"]["falseVotes1"], 12.40234375)
        self.assertEqual(old["stress"]["falseVotes2"], 13.8427734375)
        new = data["repeat/1/square/all"]
        self.assertEqual(new["equal"]["net"], 11.279296875)
        self.assertEqual(new["stress"]["autonomous"], -2.9296875)
        self.assertGreater(data["repeat/1/square/first"]["stress"]["autonomous"], 0)
        self.assertLess(data["repeat/1/square/second"]["stress"]["autonomous"], 0)

    def test_compare_same_openings_including_failure(self):
        rows = parse("decisions.csv")
        g = [
            r
            for r in rows
            if (r["source"], r["level"], r["grid"], r["fullAction"], r["refAction"])
            == ("repeat", "1", "square", "pursue", "deliver")
        ]
        self.assertEqual(
            {r["model"]: (r["n"], r["full_cargo"], r["ref_cargo"]) for r in g},
            {
                "deliver": ("67", "67", "67"),
                "pursue": ("67", "34", "9"),
                "regular-unknown": ("67", "34", "67"),
            },
        )
        ex = parse("exposure.csv")
        for team in (r for r in parse("teams.csv") if r["part"] == "all"):
            matched = [
                x for x in ex if all(team[k] == x[k] for k in ("grid", "source", "level", "model", "side"))
            ]

            def total(k, group=matched):
                return sum(int(r[k]) for r in group)

            self.assertEqual(total("cargo") + total("closedCargo") + total("missingCargo"), 256)
            self.assertEqual(total("escort") + total("closedEscort") + total("openEscort"), 256)
            self.assertEqual(total("missingCargo"), int(team["cargoUnknown"]))
            self.assertEqual(total("openEscort"), int(team["open"]))
            self.assertLessEqual(total("cargoLater"), total("cargoNoActor"))
            self.assertLessEqual(total("cargoNoActor"), total("missingCargo"))

    def test_rescue_is_a_tactic(self):
        for src in ("archive", "repeat"):
            xs = {
                r["mode"]: F(r["confirmedGap"])
                for r in parse("rescue.csv")
                if r["role"] == "regular" and r["source"] == src
            }
            self.assertEqual(set(xs), {"normal", "cover", "clear", "pull"})
            self.assertNotEqual(sum(xs.values()) / 4, xs["pull"])

    def test_source_logistics_consumes_real_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            edition = plague_edition.build(tmp)
            supplies = report.logistics(edition)
            save(Path(tmp), "supply", supplies)
            self.assertEqual(
                (Path(tmp) / "supply.csv").read_bytes(), (report.PUBLIC / "supply.csv").read_bytes()
            )
        for demand in ("patients", "reserve"):
            r = {
                x["order"]: (x["clinic"], x["grain"])
                for x in supplies
                if x["layout"] == "split-line" and x["demand"] == demand and x["pace"] == "fast"
            }
            self.assertEqual(r, {"clinic": (1, 0), "granary": (0, 1), "split": (1, 1)})

    def test_one_driver_no_fourth_rescuer(self):
        from strength.adventure import priority_driver_report as one

        info = one.public()
        self.assertFalse(info["rankEligible"])
        self.assertFalse(info["threePersonRescue"])
        rows = parse("driver.csv")
        self.assertEqual(sum(int(x["roadWon"]) for x in rows), 1918)
        for r in rows:
            if r["roadWon"] == "0":
                self.assertFalse(r["receipt"] or r["pursuitH6"])
                continue
            self.assertIn(int(r["standingCost"]), (0, 3))
            self.assertLess(int(r["pursuitH6"]), int(r["receipt"]))
            self.assertGreaterEqual(int(r["receipt"]) - int(r["depart"]), 15000 + int(r["standingCost"]))
            self.assertLessEqual(int(r["receipt"]), 21600)
            self.assertIn(int(r["receipt"]) - int(r["wholeReceipt"]), (0, -3))
        display = page.model()["shipments"]
        self.assertEqual(
            display["repeat/1/square/all"], {"full": [256, 254, 254, 253], "ref": [256, 231, 231, 231]}
        )
        self.assertTrue(all("/1/" in k for k in display))

    def test_signed_view(self):
        self.assertEqual(page.render(), page.PAGE.read_bytes())
        self.assertIn('href="priorities.html"', (page.PAGE.parent / "junction.html").read_text())
        self.assertEqual(len(page.model()["groups"]), 24)
