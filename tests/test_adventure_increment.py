"""Negative controls and evidence checks for the isolated incremental runs."""

from __future__ import annotations
import csv, gzip, json, lzma, sqlite3, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from strength.adventure.validation import digest, encode

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tools/adventure_increment"
PUBLIC = ROOT / "docs/work-notes/increment-20261229"


def read(name):
    return json.loads(lzma.decompress((PUBLIC / name).read_bytes()))


class Contracts(unittest.TestCase):
    def setUp(self):
        path = patch.object(sys, "path", [str(HERE), *sys.path])
        modules = patch.dict(sys.modules)
        self.addCleanup(path.stop)
        self.addCleanup(modules.stop)
        modules.start()
        path.start()

    def test_assignment_and_late_decision_are_part_of_the_key(self):
        from rotate13 import binding

        q = (7, (1, 2, 0, 3), ("A", "B", "C"))
        mode = ("example", 1, 12, "square", "station")
        key = binding("v1", q, mode, "same card and all eligible helpers", "first")
        for args in (
            ("v1", q, mode, "other resources held in reserve", "first"),
            ("v2", q, mode, "same card and all eligible helpers", "first"),
            (
                "v1",
                q,
                (*mode[:3], "alternating", "station"),
                "same card and all eligible helpers",
                "first",
            ),
            ("v1", (8, *q[1:]), mode, "same card and all eligible helpers", "first"),
            (
                "v1",
                (7, q[1], ("A", "D", "C")),
                mode,
                "same card and all eligible helpers",
                "first",
            ),
            ("v1", q, mode, "same card and all eligible helpers", "second"),
        ):
            self.assertNotEqual(key, binding(*args))

    def test_corrupt_control_is_recomputed(self):
        from rotate13 import load_saved

        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            d = [6, [7, 0], [[0, 1, 2, 3, 4, "original"]]]
            signed = {"6": digest(d)}
            p = folder / "6.gz"
            p.write_bytes(gzip.compress(encode(dict(proof=digest(d), batch=d))))
            self.assertTrue(load_saved(folder, 6, signed))
            d[-1][0][-1] = "edited"
            p.write_bytes(gzip.compress(encode(dict(proof=digest(d), batch=d))))
            self.assertFalse(load_saved(folder, 6, signed))
            p.write_bytes(b"short")
            self.assertFalse(load_saved(folder, 6, signed))

    def test_attack_support_is_closed(self):
        from finite import supported

        hit = dict(kind="attack", bonus=5, flat=3, dice=[[1, 8, 1]])
        job = dict(target=dict(hp=5, ac=12, count=1), turns=[[hit]])
        self.assertEqual(supported(job)[0], "convolution")
        self.assertEqual(
            supported(dict(job, turns=[[dict(hit, studied=True), hit]]))[0], "dp"
        )
        for k in (
            "ifHit",
            "movement",
            "hewedTarget",
            "unknown",
            "chanceFlag",
            "resourceShares",
            "newOwnerTurn",
            "conditionalEdge",
        ):
            self.assertIsNone(supported(dict(job, turns=[[dict(hit, **{k: True})]])))
        self.assertIsNone(supported(dict(job, target={**job["target"], "count": 2})))
        self.assertIsNone(supported(dict(job, actorReport=True)))

    @unittest.skipIf(sys.platform == "win32", "worker driver is POSIX")
    def test_ready_only_not_just_same_die(self):
        from exchange import build, Exchange, tag

        r = dict(
            turns=[[dict(dice=[1, 8], key="A"), dict(dice=[1, 8], key="A")]], salt=1
        )
        k = tag("v", r, 256, 20)
        for j in (
            tag("v", r, 256, 21),
            tag("v", r, 8192, 20),
            tag("v2", r, 256, 20),
            tag("v", dict(r, salt=2), 256, 20),
            tag(
                "v",
                dict(r, turns=[[r["turns"][0][0], dict(r["turns"][0][1], key="B")]]),
                256,
                20,
            ),
        ):
            self.assertNotEqual(j, k)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "experiment.db"
            build(p)
            with closing(sqlite3.connect(p)) as db, closing(sqlite3.connect(p)) as peer:
                a = Exchange(db, 0, "ready")
                b = Exchange(peer, 1, "ready")
                actor = lambda: NS(physics="v", values={}, reused=0)
                one, two = actor(), actor()
                h = b"original"
                a.begin(one, {h: r}, 256, 20)
                q = {h: r}
                b.begin(two, q, 256, 20)
                self.assertFalse(q)
                self.assertNotIn(h, two.values)
                one.values[h] = [12.0, 3, 1, 0]
                a.finish(one, [(h, r)], [h])
                b.finish(two, [], [h, h])
                self.assertEqual(two.values[h], one.values[h])
                self.assertEqual(b.stats["saved"], 1)
                c = Exchange(db, 2, "ready")
                three = actor()
                c.begin(three, {h: r}, 256, 20)
                self.assertEqual(three.values[h], one.values[h])

    def test_one_target_probability_and_charged_pool(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("closed standalone check")
        import shutil, subprocess

        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("C++ compiler unavailable")
        from numerical import validate

        with tempfile.TemporaryDirectory() as name:
            exe = Path(name) / "solve"
            subprocess.run(
                [
                    compiler,
                    "-std=c++17",
                    "-O2",
                    "-ffp-contract=off",
                    "-fno-fast-math",
                    str(HERE / "absorb.cpp"),
                    "-o",
                    str(exe),
                ],
                check=True,
            )
            self.assertEqual(validate(exe), 9)


class Evidence(unittest.TestCase):
    def test_analytic_scope(self):
        data = read("jobs.json.xz")
        self.assertFalse(data["rankEligible"])
        items = data["rows"]
        self.assertEqual(len(items), 20213)
        self.assertEqual(len({s[0] for s in items}), len(items))
        self.assertEqual(sum(not s[3] for s in items), 6556)
        self.assertEqual(sum(s[6] is not None for s in items), 14610)
        for h, t, n, prior, ref, old, exact, full, cap in items:
            self.assertEqual(t in ("convolution", "dp"), exact is not None)
            if exact:
                self.assertTrue(
                    0 <= exact[1] <= exact[0] + 1e-10
                    and 0 <= exact[2] <= 1
                    and exact[3] >= 0
                )
        with (PUBLIC / "breakdown.csv").open(encoding="utf8") as f:
            for v in csv.DictReader(f):
                group = [
                    s
                    for s in items
                    if (v["scope"] == "all" or bool(s[3]) == (v["scope"] == "shared"))
                    and v["kind"] == s[1]
                    and int(v["trials"]) in (0, s[2])
                ]
                self.assertEqual(int(v["unique"]), len(group))
                self.assertEqual(int(v["referenceNS"]), sum(s[4] for s in group))

    def test_single_save_returns_the_other_trace(self):
        sample = read("branch.json.xz")
        self.assertFalse(sample["rankEligible"])
        a, b, c, d = sample["cards"]
        self.assertEqual(a["actions"], b["actions"])
        self.assertNotEqual(a["events"], b["events"])
        self.assertEqual(sample["first"], 14)
        self.assertEqual(a["events"][13], b["events"][13])
        self.assertEqual(a["events"][13][-1], 8)
        from strength.adventure.volunteer_trios import DETAIL

        for v, dead, pending in ((a, 4, 0), (b, 2, 2), (c, 2, 2), (d, 4, 0)):
            outcome = dict(zip(DETAIL, v["output"][1][0], strict=True))
            self.assertEqual(v["status"], outcome)
            self.assertEqual(outcome["safe"], 0)
            self.assertEqual(outcome["dead"], dead)
            self.assertEqual(outcome["loss"].bit_count(), dead)
            self.assertEqual(outcome["open"], pending)
            self.assertFalse(v["delivery"])
        for old, changed in [(a, d), (b, c)]:
            self.assertEqual(len(changed["interventions"]), 1)
            for field in ("actions", "events", "output"):
                self.assertEqual(old[field], changed[field])
        feat = json.loads((PUBLIC / "grants.json").read_bytes())
        self.assertFalse(feat["rankEligible"])
        for case in feat["subjects"]:
            self.assertEqual(case["status"], "reviewed")
            self.assertEqual(
                sorted(j for row in case["profiles"] for j in row["choices"]),
                list(range(8)),
            )
            for row in case["profiles"]:
                if row["evocation"]:
                    for spell in ("Fireball", "Wall of Force"):
                        self.assertEqual(
                            row["receipts"][spell]["basis"], "evocation-adept-always"
                        )

    def test_funded_menu_replay_and_figure(self):
        with patch.object(sys, "path", [str(HERE), *sys.path]):
            import render
        self.assertEqual(
            render.render(PUBLIC), (PUBLIC / "timing.html").read_text(encoding="utf8")
        )
        archive = read("damage.json.xz")
        for item in json.loads((PUBLIC / "menus.json").read_bytes())["actors"]:
            baseline = archive["rows"][item["identity"]]["cold"]
            self.assertEqual(item["scope"], baseline["verified"])
            c = item["catalogue"]
            self.assertEqual(c["reused"] + c["computed"], item["scope"]["fixed_cards"])

    def test_old_tie_failure_and_new_stable_routes(self):
        x = read("selections.json.xz")
        self.assertGreater(x["path-incremental"]["example"]["Xt"]["damage"], 84)
        for k in ("summary", "raw", "stageEdits", "shares", "example"):
            self.assertEqual(x["stable-incremental"][k], x["stable-incrementalFull"][k])
        for v in x.values():
            self.assertEqual(len(v["summary"]), 18)
            self.assertFalse(v["rankEligible"])
        self.assertEqual(x["stable-keep"]["stageEdits"]["8192"][2:], [0, 0])
        self.assertLessEqual(x["stable-incremental"]["example"]["Xt"]["damage"], 84)

    def test_signed_actor_comparison(self):
        results = read("damage.json.xz")
        self.assertFalse(results["rankEligible"])
        for sub, expected in zip(
            ("Fighter/Champion/XPHB", "Cleric/Life Domain/XPHB", "Wizard/Evoker/XPHB"),
            (20213, 18810, 39471),
            strict=True,
        ):
            s = results["rows"][sub]
            cold, warm = s["cold"], s["warm"]
            self.assertEqual(cold["clocks"]["new"], expected)
            self.assertEqual(warm["clocks"]["new"] + warm["clocks"]["disk"], expected)
            self.assertEqual(cold["evidence"], warm["evidence"])
            self.assertEqual(cold["order"], warm["order"])
            self.assertEqual(cold["lanes"], warm["lanes"])
            self.assertEqual(len(cold["lanes"]), 6)
            self.assertTrue(all(len(items) == 10 for items in cold["lanes"].values()))

    def test_all_rotations_and_ownership(self):
        proof = read("gate.json.xz")
        self.assertFalse(proof["rankEligible"])
        self.assertEqual(len(proof["ordered"]), 572 * 7 * 2)
        self.assertEqual(sum(len(q[-1]) for q in proof["ordered"]), 12584)
        from fractions import Fraction

        for i, name, mode, paths, rows in proof["ordered"]:
            self.assertEqual(sum(Fraction(r[1]) for r in rows), 1)
            self.assertEqual(paths["worlds"], len(rows))
            self.assertIn(mode, ("square", "alternating"))
            self.assertLess(i, 572)
            for (
                pick,
                _,
                sign,
                journal,
                payment,
                credit,
                time,
                dead,
                actions,
                spent,
            ) in rows:
                self.assertTrue(pick.startswith(name + ":"))
                self.assertTrue(0 <= credit[0] <= credit[1] <= 2)
                self.assertTrue(all(len(q) == 64 for q in (journal, payment, sign)))
                self.assertLessEqual(
                    actions.get("Magic Missile", 0) + actions.get("Cure Wounds", 0),
                    sum(spent),
                )
        tests = json.loads((PUBLIC / "gate-checks.json").read_bytes())
        self.assertEqual(len({v["trial"]["proof"] for v in tests["pilots"]}), 1)
        self.assertTrue(tests["profiles"]["gateE"]["steps"] > 0)
        self.assertEqual(tests["profiles"]["gateL"]["steps"], 0)
        self.assertTrue(tests["profiles"]["gateL"]["payments"] > 0)
        for _, _, roles, counts, examples, transitions in tests["missed"]:
            self.assertEqual(counts["pairs"], sum(t[-1] for t in transitions))
            self.assertEqual(
                counts["trial"], sum(n for a, b, n in transitions if a != b)
            )
            if not any(
                "/" in role and not role.startswith("Fighter/") for role in roles
            ):
                self.assertFalse(counts["body"])

    def test_one_extra_seat_does_not_rewrite_two_independent_controls(self):
        data = read("field.json.xz")
        cases = data["tasks"]
        for a, b in (("controls", "increment"), ("editFull", "edit")):
            self.assertEqual(cases[a]["receipt"], cases[b]["receipt"])
            self.assertEqual(
                sum(n for who, _, n in cases[b]["expenses"] if who == "hit"),
                2 * 572 * 2 * 2,
            )
        self.assertNotEqual(cases["edit"]["receipt"], cases["controls"]["receipt"])
        self.assertEqual(len(cases["edit"]["effects"]["crossings"]), 11)
        for term in ("life", "fighter", "evoker"):
            r = cases[term]
            self.assertIn(r["matches"], cases)
            self.assertEqual(len(r["checks"]), 8)
            self.assertTrue(all(t[-1]["mass"] == 286 * 10**12 for t in r["checks"]))
        with (PUBLIC / "segments.csv").open(encoding="utf8") as f:
            s = list(csv.DictReader(f))
        for k in {row["identity"] for row in s}:
            for mode in ("active", "wall"):
                rows = [r for r in s if r["identity"] == k and r["view"] == mode]
                self.assertTrue(all(r["completeArticle"] == "False" for r in rows))
                self.assertEqual([int(r["position"]) for r in rows], [1, 2, 3, 4])
                self.assertAlmostEqual(
                    sum(float(r["seconds"]) for r in rows),
                    float(rows[0]["measuredSum"]),
                    7,
                )

    def test_cross_request_physics_and_payers(self):
        from collections import defaultdict

        runs = read("dispatch.json.xz")
        ids = defaultdict(set)
        for folder, v in runs.items():
            self.assertFalse(v["rankEligible"])
            for r in v["rows"]:
                ids[(r["actor"], tuple(v["lanes"]))].add(
                    (r["payments"], r["values"], r["queries"])
                )
                self.assertEqual(
                    r["stats"]["eligible"],
                    r["stats"]["solved"] + r["stats"].get("saved", 0),
                )
        self.assertTrue(ids)
        self.assertEqual({len(a) for a in ids.values()}, {1})


if __name__ == "__main__":
    unittest.main()
