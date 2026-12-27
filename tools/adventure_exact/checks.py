"""Isolated regression tests for the timing pilots and the disk budget."""

import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import compare
import crown
import jobs
import sizing
import slabs
import vault

from strength.adventure import grid_policy
from strength.adventure.validation import encode


class Decisions(unittest.TestCase):
    def test_reject_different_roster(self):
        a = {
            "q": {"window": "default", "scenario": {"variant": "default", "localWatch": False}},
            "role": "field",
        }
        b = {
            "q": {"window": "split", "scenario": {"variant": "split", "localWatch": False}},
            "role": "field",
            "forecast": True,
        }
        with (
            patch.object(compare.road_reuse, "receipts", return_value=[{"spec": a}, {"spec": b}]),
            self.assertRaisesRegex(ValueError, "non-equivalent"),
        ):
            compare.load(None)

    def test_site_policy(self):
        parties, pin = crown.material()
        self.assertEqual(len(parties["Cleric"]), 18)
        self.assertEqual(sum(round(v["weight"] * 10000) for v in parties["Cleric"]), 10000)
        self.assertEqual(len(pin), 64)

    def test_round_trip_indices(self):
        for exits in (1, 2):
            g = jobs.Group("budget", 11, "actor", "", 18, exits, "unused")
            for n in (0, exits - 1, exits, 19 * exits, g.count // 2 - 1, g.count // 2, g.count - 1):
                self.assertEqual(g.offset(*g.decode(n)), n)
            for bad in (-1, g.count):
                with self.assertRaises(ValueError):
                    g.decode(bad)
        with self.assertRaises(ValueError):
            g.offset(0, 1, 572, 0)
        with self.assertRaises(ValueError):
            jobs.Start(5419990000, (0, 1, 2, 3), ("Paladin", "Ranger", "Warlock"))

    def test_bad_distances(self):
        with self.assertRaises(grid_policy.RangeConflict):
            crown.audit("square", 0, [[5]])

        def audit(mode, key, x):
            if x < 0:
                raise grid_policy.RangeConflict("wrong edge")

        p = {"square": {1: -1, 2: 1}, "alternating": {1: 1, 2: 1}}
        self.assertEqual(grid_policy.choose(p, audit)["primary"], "alternating")
        p["alternating"][2] = -1
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(p, audit)
        del p["alternating"][2]
        with self.assertRaises(ValueError):
            grid_policy.choose(p, audit)

    def test_round_trip(self):
        values = [
            {"hp": 3, "slots": [2, 1], "version": "same"},
            {"hp": 3, "slots": [2, 0], "version": "same"},
        ]
        rows = [{"audit": [{"before": {"p": 0}, "after": {"p": 1}}, {"before": [1], "at": 104}]}]
        data = slabs.restore(encode([values, rows, {"id": "x"}]))
        self.assertNotEqual(data[0]["audit"][0]["before"], data[0]["audit"][0]["after"])
        self.assertEqual(data[0]["audit"][1]["before"], values[1])
        for n in (-1, True, 2):
            with self.subTest(n=n), self.assertRaises(ValueError):
                slabs.restore(encode([values, [{"audit": [{"before": [n]}]}], {}]))

    def test_receipt_complete(self):
        root = Path(__file__).resolve().parent
        lab = root.parents[1] / "docs/work-notes/exact-20261228"
        records = json.loads((lab / "checks.json").read_bytes())
        self.assertFalse(records["rankEligible"])
        for name, pin in records["programs"].items():
            self.assertEqual(vault.sha((root / name).read_bytes()), pin)
        expected = json.loads((lab.parent / "light-20261227/events.json").read_bytes())["thin"][
            "rows"
        ]
        records = json.loads((lab / "road.json").read_bytes())["rows"]
        self.assertEqual(len(records), 9)
        for r in records:
            labels = []
            for index, _, items, _ in r["rows"]:
                self.assertEqual(
                    [item[0] for item in items],
                    [index, index ^ 1] if r["kind"] == "pair" else [index],
                )
                for n, signature, stat in items:
                    self.assertEqual(signature, expected[n][2])
                    self.assertEqual(stat, expected[n][3][0] if r["detail"] else None)
                    labels.append(n)
            self.assertEqual(
                sorted(labels),
                sorted(list(range(16)) * (2 if r["kind"] == "pair" and r["cores"] == 16 else 1)),
            )
        lines = json.loads((lab / "crown.json").read_bytes())
        for k in ("measure", "alternate"):
            rows = lines[k]
            self.assertEqual({r["mode"] for r in rows}, {"shared", "full"})
            self.assertEqual({r["runs"] for r in rows}, {8008, 21736})
            self.assertEqual(len({r["complete"] for r in rows}), 1)
            self.assertTrue(all(r["costs"]["charge"] + r["costs"]["open"] == 20592 for r in rows))

    def test_published_estimate(self):
        lab = Path(__file__).resolve().parents[2] / "docs/work-notes/exact-20261228"
        if not (lab / "prices.json").exists():
            self.fail("archival outputs not installed")
        hints = json.loads((lab / "prices.json").read_bytes())
        budget = sizing.estimates(hints, 800 * vault.GIB)
        self.assertEqual(budget["open"], 163471880)
        self.assertEqual(budget["positions"], 248039792)
        self.assertGreater(budget["availableForUnknownPerRow"], 2700)
        self.assertLess(budget["ifTwoCopies"], 1300)
        self.assertEqual([r["fits"] for r in budget["unknownCases"]][-2:], [True, False])
        self.assertFalse(budget["rankEligible"])
        checks = json.loads((lab / "checks.json").read_bytes())
        for name, sha in checks["files"].items():
            self.assertEqual(vault.sha((lab / name).read_bytes()), sha)


@unittest.skipUnless(
    sys.platform.startswith("linux") and shutil.which("zstd"), "requires local Linux Zstandard"
)
class Archive(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.epoch = {"army": "default", "stamp": "different scenario"}
        self.store = vault.Store(self.tmp / "batch", temporary=True)
        self.free = shutil.disk_usage(Path.home())
        # Inject a deterministic filesystem report only for boundary tests.
        self.probe = patch.object(
            vault.shutil, "disk_usage", return_value=self.free._replace(free=800 * vault.GIB)
        )
        self.probe.start()
        self.addCleanup(self.probe.stop)

    def test_reservation(self):
        self.assertEqual(vault.RESERVE, 300 * (1 << 30))
        vault.check(vault.RESERVE + 41, 41)
        with self.assertRaises(vault.NoRoom):
            vault.check(vault.RESERVE + 40, 41)
        for free in (vault.RESERVE - 1, vault.RESERVE + vault.SLACK):
            with (
                self.subTest(free=free),
                patch.object(
                    vault.shutil, "disk_usage", return_value=self.free._replace(free=free)
                ),
                self.assertRaises(vault.NoRoom),
                self.store,
            ):
                self.fail("should refuse before writing")
        self.assertFalse(self.store.root.exists())

    def test_changed_space_after_first_block(self):
        class Disrupt(io.BytesIO):
            def read(inner, n):
                if inner.tell() > 0:
                    mocked.return_value = self.free._replace(free=vault.RESERVE)
                return super().read(n)

        with self.store as st:
            with (
                patch.object(
                    vault.shutil,
                    "disk_usage",
                    return_value=self.free._replace(free=800 * vault.GIB),
                ) as mocked,
                self.assertRaises(vault.NoRoom),
            ):
                st.save(Disrupt(b"Q" * vault.BLOCK + b"end"), self.epoch)
            self.assertFalse((st.root / "manifest").exists())
            self.assertEqual(st.installed, 1)
            tag, _ = st.save(io.BytesIO(b"Q" * vault.BLOCK + b"end"), self.epoch)
            self.assertEqual(st.hit, 1)
            self.assertEqual(sum(map(len, st.read(tag, self.epoch))), vault.BLOCK + 3)

    def test_non_overwriting(self):
        body = b"abc" * 50000
        with self.store as st:
            name, meta = st.save(io.BytesIO(body), self.epoch)
            size = st.used
            self.assertEqual(st.save(io.BytesIO(body), self.epoch)[0], name)
            self.assertEqual(st.used, size)
            with self.assertRaises(ValueError):
                list(st.read(name, {"army": "other"}))
            temp = self.tmp / "copy"
            st.restore(name, self.epoch, temp)
            self.assertEqual(temp.read_bytes(), body)
            with self.assertRaises(ValueError):
                st.restore(name, self.epoch, temp)
            key = meta["blocks"][0][0]
            (st.root / "block" / key[:2] / key).write_bytes(b"unreadable")
            with self.assertRaises(ValueError):
                st.restore(name, self.epoch, self.tmp / "other")
            self.assertFalse((self.tmp / "other").exists())
            self.assertFalse(list(self.tmp.glob(".stage-*")))

    def test_single_writer(self):
        with (
            self.store as st,
            self.assertRaises(BlockingIOError),
            vault.Store(st.root, temporary=True),
        ):
            self.fail("concurrent write")

    def test_float_bits_and_keys(self):
        body = bytes.fromhex("0000000000000080 0100000000000000 000000000000f03f")
        with self.store as st:
            tag, stats = st.save(io.BytesIO(body), self.epoch)
            self.assertEqual(b"".join(st.read(tag, self.epoch)), body)
            self.assertEqual(st.get(stats["blocks"][0]), body)
            with self.assertRaises(ValueError):
                list(st.read("../hello", self.epoch))

    def test_quota(self):
        with (
            vault.Store(self.tmp / "limited", temporary=True, quota=1) as st,
            self.assertRaises(vault.NoRoom),
        ):
            st.save(io.BytesIO(b"z"), self.epoch)


if __name__ == "__main__":
    unittest.main(verbosity=2)
