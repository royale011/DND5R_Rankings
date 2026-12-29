"""Verify paired receipts and fail-closed routing without requiring any GPU or full private data."""

import csv, json, lzma, hashlib, shutil, subprocess, tempfile, unittest, os
from dataclasses import replace
from pathlib import Path
from datetime import date
from fractions import Fraction
from unittest.mock import patch

from strength.adventure.adoption_evidence import Window, Discovery, Observation, summarize
from strength.adventure.validation import encode
from strength.physical_workers import physical_cpus
from tools.adventure_native import (
    placement as p,
    routing as r,
    eligibility,
    report,
    portions,
    processor_report,
    extended,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/adventure_native"
DATA = ROOT / "docs/work-notes/native-20261229"


def read(name):
    s = (DATA / name).read_bytes()
    return json.loads(lzma.decompress(s) if name.endswith(".xz") else s)


class Placement(unittest.TestCase):
    def test_mask_topology_and_lease(self):
        cores = (2, 5, 6, 9)
        groups = ((32, (2, 9)), (32, (5, 6)))
        self.assertEqual(p.cpus_by_group(cores, groups, 2), ((2, 9), (2, 5)))
        with self.assertRaises(ValueError):
            p.cpus_by_group(cores, ((42, (2, 9, 5, 5)),), 3)
        with patch.object(p, "caches", side_effect=OSError):
            self.assertEqual(p.topology(cores), [(None, cores)])
        a = p.candidates(cores, groups, 44, 4, ["group", "background"])
        self.assertEqual([v.name for v in a], ["group@2,9", "group@2,5"])
        self.assertEqual(p.candidates(cores, groups, 256, 1, ["background"]), [])
        with patch.object(p.shutil, "disk_usage") as disk:
            disk.return_value.free = 300 << 30
            with self.assertRaises(ValueError):
                p.profile(DATA, 512, 1, 300 << 30)

    def test_validation_may_reverse_or_disallow_winner(self):
        array = lambda nums: [dict(verified=True, x=x) for x in nums]
        a = dict(old=array([10] * 6), new=array([1, 1, 1, 9, 10, 12]))
        self.assertEqual(p.choose(a, "old", "x"), ("old", "holdout"))
        a["new"] = array([9.5] * 6)
        self.assertEqual(p.choose(a, "old", "x")[0], "old")
        a["new"] = array([2] * 6)
        self.assertEqual(p.choose(a, "old", "x"), ("new", "confirmed"))
        a["new"][4]["verified"] = False
        with self.assertRaises(ValueError):
            p.choose(a, "old", "x")

    def test_cache_is_only_a_hint(self):
        with tempfile.TemporaryDirectory() as d:
            key = Path(d) / "plan"
            profile = dict(volume="ssd", eligible=[1, 7], kernel="same", input="closed")
            p.write_cache(key, profile, "safe", 5)
            self.assertEqual(p.read_cache(key, profile, {"safe"})["expectMS"], 5)
            for name in profile:
                self.assertIsNone(
                    p.read_cache(key, dict(profile, **{name: "different"}), {"safe"})
                )
            self.assertIsNone(p.read_cache(key, profile, {}))
            for data in (
                b"broken",
                b"[]",
                json.dumps(
                    dict(scope=p.token(profile), selected=[], expectMS=1)
                ).encode(),
            ):
                key.write_bytes(data)
                self.assertIsNone(p.read_cache(key, profile, {}))

    def test_enqueue_is_based_on_completion(self):
        node = r.Offer("aa", "cpu", "x", 0, 0, 0, True, True, True)
        gpu = r.Offer("bb", "combined", "y", 0, 1, 400, False, True, True)
        known = {
            ("aa", "cpu"): dict(scope="x", wallMS=10, passed=True),
            ("bb", "combined"): dict(scope="y", wallMS=4, passed=True),
        }
        self.assertEqual(r.allocate(node, [gpu], known), (node, 10))
        self.assertEqual(r.allocate(node, [gpu], known, repeats=100)[0], gpu)
        hot = replace(gpu, ready=True)
        self.assertEqual(r.allocate(node, [hot], known), (hot, 5))
        for change in [
            dict(profile="new"),
            dict(queue_ms=5),
            dict(transfer_ms=None),
            dict(available=False),
            dict(verified=False),
        ]:
            self.assertEqual(r.allocate(node, [replace(hot, **change)], known)[0], node)
        with self.assertRaises(ValueError):
            r.allocate(replace(node, available=False), [hot], known)

    def test_reject_partial_device_results_and_retry_in_order(self):
        jobs = [dict(salt=4), dict(salt=3)]

        def fail(data):
            data.pop()
            raise MemoryError

        for run in (fail, lambda a: [], lambda a: list(reversed(a))):
            result = r.dispatch(
                jobs, True, run, lambda a, b: a == b, lambda v: [m["salt"] for m in v]
            )
            self.assertEqual(result, [4, 3])
        self.assertEqual(
            r.dispatch(jobs, True, lambda a: a, lambda a, b: a == b, lambda x: None),
            jobs,
        )


class Evidence(unittest.TestCase):
    def setUp(self):
        d = lambda day: date(2026, 12, day)
        self.d = d
        self.window = Window("X", "combo", d(2), d(18), d(18), d(23), "matched")
        self.obs = Observation(
            "a",
            "post",
            "X",
            "combo",
            "matched",
            "new",
            d(10),
            d(19),
            d(20),
            d(7),
            d(9),
            True,
            True,
            already_owned=False,
            legal_opportunity=True,
        )

    def rate(self, *values, kind="new"):
        return summarize(self.window, values, kind=kind, complete_denominator=True)

    def test_preview_and_unreported_are_not_legal_exposure(self):
        d = self.d
        x = self.obs
        concept = Discovery("early", "X", "combo", d(2), d(3), "preview")
        self.assertTrue(concept.visible(self.window))
        with self.assertRaises(TypeError):
            self.rate(concept)
        self.assertIsNone(summarize(self.window, [x], kind="new")["rate"])
        for change in [
            dict(edition="old"),
            dict(available=None),
            dict(table_since=None),
            dict(eligible=None),
            dict(legal_opportunity=False),
            dict(at=d(6)),
            dict(at=d(8)),
            dict(captured=d(24)),
            dict(already_owned=True),
            dict(positive=None),
        ]:
            self.assertIsNone(self.rate(replace(x, **change))["rate"])
        with self.assertRaises(ValueError):
            self.rate(replace(x, reported=d(4)))

    def test_deduplicate_and_separate_denominators(self):
        x = self.obs
        d = self.d
        other = replace(x, unit="b", positive=False)
        a = self.rate(
            x,
            replace(x, source="mirror"),
            other,
            replace(other, at=d(12), positive=True),
        )
        self.assertEqual(
            (a["denominator"], a["numerator"], a["rate"]), (2, 1, Fraction(1, 2))
        )
        self.assertIsNone(self.rate(x, other, replace(x, positive=False))["rate"])
        held = replace(x, kind="held", at=d(18))
        self.assertEqual(
            self.rate(held, replace(held, unit="z", at=d(15)), kind="held")[
                "denominator"
            ],
            1,
        )
        used = replace(x, kind="used", joint=True, executable=True, opportunity="A")
        self.assertEqual(
            self.rate(
                used,
                replace(used, opportunity="B", positive=False),
                replace(used, source="mirror"),
                kind="used",
            )["rate"],
            Fraction(1, 2),
        )
        self.assertIsNone(self.rate(used, replace(used, at=d(11)), kind="used")["rate"])
        self.assertIsNone(
            self.rate(replace(used, joint=True, executable=None), kind="used")["rate"]
        )

    def test_legal_strategy_vs_loadout(self):
        a = eligibility.audit()
        self.assertEqual(encode(a), (DATA / "eligibility.json").read_bytes())
        self.assertEqual(a["growth"]["groups"][0]["first"], "build")
        row = a["assignment"]["groups"][0]
        self.assertEqual(row["first"], "assignment")
        self.assertIn("replacement", row["participants"])
        self.assertTrue(row["retainLegalObservations"])
        tests = a["checks"]
        self.assertEqual(tests["declared"]["actions"], 2)
        self.assertFalse(tests["expired"]["reusableSuffix"])
        self.assertTrue(tests["expired"]["attempt"])
        self.assertFalse(tests["expired"]["effective"])
        self.assertFalse(tests["toggle-skilled"]["help"])
        self.assertTrue(tests["toggle-skilled"]["effective"])
        self.assertEqual(tests["unknown"]["coverage"], "unknown-selection")
        for flag in (
            "willing",
            "touch",
            "verbal",
            "somatic",
            "available_action",
            "willing_to_concentrate",
        ):
            self.assertFalse(tests["toggle-" + flag]["attempt"])


class Archived(unittest.TestCase):
    def test_regenerate_tables(self):
        with tempfile.TemporaryDirectory() as d:
            place = Path(d)
            report.report(DATA, place)
            processor_report.analyze(DATA, place)
            self.assertGreater(extended.analyze(DATA, place), 0)
            portions.make(DATA / "stages.json", place / "scope.csv")
            self.assertEqual(len(list(place.glob("*.csv"))), 7)
            for item in place.iterdir():
                self.assertEqual(
                    item.read_bytes(), (DATA / item.name).read_bytes(), item.name
                )
        with (DATA / "scope.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual((len(rows), sum(bool(x["seconds"]) for x in rows)), (24, 14))
        self.assertTrue(
            all(x["rankEligible"] == x["replaceFullEstimate"] == "False" for x in rows)
        )

    def test_first_differing_field_invalidates_claim(self):
        a = read("hosts.json.xz")
        a["sustain"]["windows8"]["records"]["singlePass"][0][-1] += 1
        with self.assertRaises(ValueError):
            report.validate(DATA, a)
        x = read("hosts.json.xz")
        x["subclass"]["linux16"]["edit"]["receipts"]["updated.bin"] = "bad"
        with self.assertRaises(ValueError):
            report.validate(DATA, x)

    def test_confirmed_tuning_and_literal_replay(self):
        trial = read("confirmation.json.xz")
        first, follow, manual = [trial[k] for k in ("first", "follow", "manual")]
        self.assertEqual(
            p.choose(first["history"], first["default"], "totalMS"),
            (first["choice"], first["reason"]),
        )
        self.assertEqual(
            (first["choice"], first["scope"]), (follow["choice"], follow["scope"])
        )
        self.assertEqual(follow["reason"], "reused")
        self.assertEqual(manual["reason"], "manual")
        self.assertEqual(manual["runs"][0]["count"], 1)
        for name, h in trial["programs"].items():
            self.assertEqual(
                hashlib.sha256((SOURCE / name).read_bytes()).hexdigest(), h
            )
        self.assertEqual(trial["verification"]["edit"]["physical"], 730)
        self.assertEqual(trial["verification"]["strategy"]["positions"], 768000)
        self.assertEqual(trial["verification"]["strategy"]["held"], 4096)

    def test_display_is_not_the_precision_gate(self):
        d = read("loaded.json")
        self.assertEqual(d["subjects"], 559)
        self.assertEqual(list(d["tiers"].values()), [559, 559, 537, 537])
        self.assertEqual(len(set(d["proof"])), 2)
        self.assertEqual(d["proof"][:8], d["proof"][2:])
        self.assertEqual(sum(d["tiers"].values()), d["scores"])

    def test_semantic_inputs_match_the_paired_schedule(self):
        x = read("hosts.json.xz")["schedule"]["linux16"]["inputs"]
        for name in ("reference.mjs", "compact.mjs", "column.cpp", "bench.py"):
            self.assertEqual(
                hashlib.sha256((SOURCE / name).read_bytes()).hexdigest(), x[name]
            )
        data = read("gpu.json.xz")
        for name, h in data["linux16"]["profiles"].items():
            if (SOURCE / name).exists():
                self.assertEqual(
                    hashlib.sha256((SOURCE / name).read_bytes()).hexdigest(), h
                )
        self.assertEqual(sum(v["attacks"] for v in data["before"]["coverage"]), 167)
        self.assertTrue(
            all(data[h]["allowOfficial"] is False for h in ("linux16", "windows8"))
        )


@unittest.skipUnless(
    shutil.which("g++") and shutil.which("node") and hasattr(os, "sched_getaffinity"),
    "optional C++17 and Node",
)
class Replay(unittest.TestCase):
    def test_unseen_and_original_receipts(self):
        before = os.sched_getaffinity(0)
        try:
            os.sched_setaffinity(0, physical_cpus()[:2])
            with tempfile.TemporaryDirectory() as d:
                dst = Path(d)
                exe = dst / "trial"
                subprocess.run(
                    [
                        "g++",
                        "-std=c++17",
                        "-O2",
                        "-fno-fast-math",
                        "-ffp-contract=off",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-pthread",
                        str(SOURCE / "column.cpp"),
                        "-o",
                        str(exe),
                    ],
                    check=True,
                    timeout=60,
                )
                proof = read("digests.json")
                for command in ([str(exe)], ["node", str(SOURCE / "compact.mjs")]):
                    run = dst / str(len(command))
                    run.mkdir()
                    subprocess.run(
                        [
                            *command,
                            str(min(2, len(physical_cpus()))),
                            str(DATA / "all.txt"),
                            str(DATA / "actors.txt"),
                            str(run),
                            "bundle",
                        ],
                        check=True,
                        timeout=60,
                    )
                    with (run / "run.bin").open("rb") as f:
                        for i in range(232):
                            n = int.from_bytes(f.read(4), "little")
                            self.assertGreater(n, 0)
                            self.assertLess(n, 32 << 20)
                            self.assertEqual(
                                hashlib.sha256(f.read(n)).hexdigest(),
                                proof[str(i)][0],
                                i,
                            )
                        self.assertEqual(f.read(1), b"")
                bad = dst / "bad"
                bad.write_text((DATA / "single.txt").read_text() * 2)
                result = subprocess.run(
                    [str(exe), "1", str(bad), str(DATA / "actors.txt"), str(dst)],
                    capture_output=True,
                    timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"duplicate", result.stderr)
        finally:
            os.sched_setaffinity(0, before)
