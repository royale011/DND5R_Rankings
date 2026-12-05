"""Independent checks of influence and conditional, paired held-out confirmations."""

import csv
import json
import math
import shutil
import subprocess
import unittest
from copy import deepcopy

from strength import holdout, holdout_report, influence
from strength.formal_measures import minimum_folder
from strength.function.cold import CONFIRMS, PILOTS, TRAIN
from strength.storage import PUBLIC, ROOT
from strength.weight_preview import ASSETS, compact, dataset


class InfluenceTests(unittest.TestCase):
    def test_signed_and_undefined_shares(self):
        row = influence.Sample
        data = [row("a", 0.0, (0, 0, 0, 0)), row("b", 1.0, (2, -1, 0, 0)), row("c", 2.0, (4, -2, 0, 0))]
        result = influence.analyze(data)
        self.assertEqual([r["share"] for r in result], [2.0, -1.0, 0.0, 0.0])
        self.assertEqual([r["flips"] for r in result], [3, 0, 0, 0])
        flat = [row("a", 2.0, (1, 1, 0, 0)), row("b", 2.0, (0, 1, 0, 1))]
        self.assertTrue(all(r["share"] is None for r in influence.analyze(flat)))
        for bad in (
            [data[0], data[0]],
            [data[0], row("b", 4.0, (0, 0, 0, 0))],
            [data[0], row("b", float("nan"), (0, 0, 0, 0))],
        ):
            with self.assertRaises(ValueError):
                influence.analyze(bad)

    def test_publication(self):
        edition = json.loads((PUBLIC / "current.json").read_bytes())["release"]
        folder = PUBLIC / "score-tables" / edition
        counts = influence.check(folder, edition)
        self.assertEqual(
            sum(counts.values()),
            json.loads((folder / "scores-manifest.json").read_bytes())["published_primary_stages"]
            - sum(
                r["类型"] == "base" and r["书目"] == "same" and r["主副版本"] == "采用"
                for r in csv.DictReader((folder / influence.SOURCE).read_text("utf-8-sig").splitlines())
            ),
        )
        if edition == "v2.41.4-strength-1d3c266b34a63cca":
            metrics = influence.analyze(influence.samples((folder / influence.SOURCE).read_bytes())[2])
            self.assertEqual([r["flips"] for r in metrics], [19452, 5546, 16844, 13377])
            self.assertEqual([round(100 * r["share"], 2) for r in metrics], [32.73, 9.10, 25.77, 32.41])
        if edition == holdout.EDITION:
            metrics = influence.analyze(influence.samples((folder / influence.SOURCE).read_bytes())[2])
            self.assertEqual([r["flips"] for r in metrics], [19454, 5544, 16846, 13362])
            self.assertEqual([round(100 * r["share"], 2) for r in metrics], [32.72, 9.09, 25.78, 32.41])

    @unittest.skipUnless(shutil.which("node"), "Offline JavaScript")
    def test_page_influence_matches_signed_and_changed_groups(self):
        model = dataset(minimum_folder())
        js = """const d=JSON.parse(require("fs").readFileSync(0,'utf8')), E=require(process.argv[1]);
        const xs=[E.preset(d,"default"),E.combatOnly(d,0,[50,10,22,18],null),E.preset(d,"single",2)];
        const out=xs.map(({weights,fine})=>{
          const r=E.project(d,weights.map(x=>x/100),.5,fine);
          return [0,1,2,3].map(t=>[E.influence(d,r,t),r.flatMap((v,i)=>v.rows[t]&&d.subjects[i][3]==="subclass"?[[v.id,v.rows[t].net,v.rows[t].parts]]:[])]);
        });console.log(JSON.stringify(out))"""
        result = json.loads(
            subprocess.run(
                ["node", "-e", js, str(ASSETS / "engine.js")],
                input=compact(model),
                capture_output=True,
                check=True,
            ).stdout
        )
        ref = influence.samples(
            (PUBLIC / "score-tables" / model["release"] / influence.SOURCE).read_bytes()
        )
        for j, case in enumerate(result):
            for t, (metrics, values) in enumerate(case, 1):
                pop = ref[t] if j == 0 else [influence.Sample(k, x, tuple(y)) for k, x, y in values]
                self.assertEqual(metrics["n"], len(pop))
                self.assertEqual(metrics["pairs"], math.comb(len(pop), 2))
                for expected, actual in zip(influence.analyze(pop), metrics["groups"], strict=True):
                    self.assertAlmostEqual(expected["share"], actual["share"], places=10)
                    self.assertEqual(expected["flips"], actual["flips"])
                    self.assertEqual(expected["new_ties"], actual["newTies"])


class ConfirmationTests(unittest.TestCase):
    def test_t1_c_plus_reclassification_preserves_the_signed_holdout(self):
        from strength.bands import band

        with (holdout_report.OUT / holdout_report.TABLE).open(encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 2066)
        for classify, wanted in ((holdout_report.archived_band, (193, 238, 95)), (band, (192, 233, 92))):
            totals = []
            for left, right in (("A 分", "B 分"), ("C 分", "D 分"), ("正式未舍入分", "CD 均分")):
                totals.append(sum(
                    classify(int(r["Tier"]), float(r[left])) != classify(int(r["Tier"]), float(r[right]))
                    for r in rows
                ))
            self.assertEqual(tuple(totals), wanted)

    def test_precommitment(self):
        self.assertEqual(len(holdout.roster()), 2066)
        fresh = {sd for v in holdout.SEEDS.values() for sd in v}
        self.assertEqual(len(fresh), 5)
        self.assertTrue(
            fresh.isdisjoint(
                {sd for v in CONFIRMS.values() for sd in v} | set(PILOTS) | {TRAIN, 913991, 492713}
            )
        )
        self.assertEqual(holdout.preparation("Ref", 17, "base"), "off")
        self.assertEqual(holdout.preparation("Wizard/Conjurer/AU", 17, "base"), "original")
        self.assertEqual(
            holdout.decisions()[1]["Wizard/Mage of Quandrix (UA)/UA2021MagesOfStrixhaven", 2, "standard"],
            "Wizard",
        )
        self.assertIn(
            "bindShelves({lv:spec.level,", (ROOT / "strength/function/driver.mjs").read_text("utf8")
        )

    def test_channel_order_and_opposite_sample_selection(self):
        own = [0.0] * 88
        ordinary = [0.0] * 88
        rear = [0.0] * 68
        own[:4] = [1.0, 0.3, 0.1, 0.3]
        own[20:22] = [1.0, 0.0]
        ordinary[20:22] = [0.25, 0.25]
        rear[:2] = [0.4, 0.4]
        for j, days in enumerate(([10, 3], [1, 3])):
            d, field = holdout_report.contributions(own, ordinary, rear, j)
            self.assertEqual(d, days)
            # In C, D selected the replacement. In D, C selected the candidate.
            self.assertAlmostEqual(field[0], 0.375)
            self.assertAlmostEqual(field[1], -0.25 if not j else -0.325)
        with self.assertRaises(ValueError):
            holdout_report.contributions(own[:-1], ordinary, rear, 1)

    def test_bad_job_cannot_be_relabelled(self):
        job = [1, "example", 2, "standard", False]
        row = dict(
            plan="sample",
            job=job,
            gap=0.0,
            observations={"candidate": [[0.0] * 88, [1.0] * 88]},
            arms=[["base", 1.0, "standard", "a" * 64, "b" * 64, "c" * 64]],
        )
        row["sha256"] = holdout.digest(row)
        holdout.validate(row, job, "sample")
        with self.assertRaises(ValueError):
            holdout.validate(row, job, "another")
        for arms in ([], [["base", 1.0, "x"]], [["base", 0.4, "x", *["a" * 64] * 3]]):
            invalid = dict(row, arms=arms)
            del invalid["sha256"]
            invalid["sha256"] = holdout.digest(invalid)
            with self.assertRaises(ValueError):
                holdout.validate(invalid, job, "sample")
        corrupt = deepcopy(row)
        corrupt["observations"]["candidate"][1][0] = 0.0
        with self.assertRaises(ValueError):
            holdout.validate(corrupt, job, "sample")
        corrupt.pop("sha256")
        corrupt["gap"] = 0.5
        corrupt["sha256"] = holdout.digest(corrupt)
        with self.assertRaises(ValueError):
            holdout.validate(corrupt, job, "sample")
