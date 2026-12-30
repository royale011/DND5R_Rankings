"""Acceptance tests for data layout, revision discovery and exact reuse."""

from __future__ import annotations

import json
import lzma
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
from unittest.mock import patch

from strength.adventure.verified_bytes import read_edition
from strength.function.cold_context import Cold
from tools.adventure_structures import mirror, vectors
from tools.rebuild_official_review_checklist import Row
from tools.ua_successors import candidates

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "docs/work-notes/structures-20261229"
TOOLS = BASE / "tools/adventure_structures"


def receipt(name):
    raw = (DATA / name).read_bytes()
    return json.loads(lzma.decompress(raw) if name.endswith(".xz") else raw)


class Updates(unittest.TestCase):
    def test_direct_successor_rename_and_domain_mapping(self):
        with tempfile.TemporaryDirectory() as area:
            root = Path(area)
            path = root / "5etools-unearthed-arcana/collection"
            path.mkdir(parents=True)
            old = {
                "name": "Freedom Domain",
                "shortName": "Freedom",
                "classSource": "XPHB",
                "className": "Cleric",
                "source": "XUA1",
                "reprintedAs": ["Liberty|Cleric|XPHB|XUA2"],
            }
            new = {
                "name": "Liberation",
                "shortName": "Liberty",
                "classSource": "XPHB",
                "className": "Cleric",
                "source": "XUA2",
            }
            file = path / "options.json"
            file.write_text(json.dumps({"subclass": [old, new]}))
            rows = [
                Row("- [x]", "Cleric - Freedom Domain", "old", "XUA1"),
                Row(
                    "- [x]",
                    "Wizard - Theurgy - Freedom Domain",
                    "old",
                    "UAWizardRevisited + XUA1",
                ),
            ]
            results = candidates(root, rows)
            self.assertEqual([v["kind"] for v in results], ["mapping", "revision"])
            self.assertEqual(results[1]["next"], "Cleric - Liberation")
            file.write_text(json.dumps({"subclass": [old, new, new]}))
            self.assertEqual([v["kind"] for v in candidates(root, rows)], ["inspect"])
            self.assertEqual(candidates(root, []), [])

    def test_early_publication_role_is_narrow(self):
        fake = NS(
            names={
                "candidate": {"base": False, "official": False, "class_name": "Wizard"}
            },
            paid=NS(SHARES={}),
            prepared_tuple=lambda *a: a,
            current_arm="mixed",
        )

        def pick(k, lv=2, co=1):
            return Cold.prepared(fake, k, lv, 1, 0, cohort=co)

        self.assertEqual(pick("candidate"), ("Wizard", 2, 1, 0, 0, "base"))
        self.assertEqual(pick("candidate", 3)[0], "candidate")
        self.assertEqual(pick("candidate", 1)[0], "candidate")
        self.assertEqual(pick("candidate", co=2)[0], "candidate")
        fake.names["candidate"]["class_name"] = "Bard"
        self.assertEqual(pick("candidate")[0], "candidate")
        fake.names["candidate"]["class_name"] = "Sorcerer"
        self.assertEqual(pick("candidate", 1)[0], "Sorcerer")
        fake.names["candidate"]["base"] = True
        self.assertEqual(pick("candidate")[0], "candidate")

    def test_old_publication_and_fresh_run_agree(self):
        data = receipt("old.json.xz")
        for mode, n in [("before", 56), ("corrected", 0)]:
            rows = data[mode]["rows"]
            self.assertEqual(len({(r["seat"], r["level"]) for r in rows}), 100)
            counts = [v for r in rows for v in r["metrics"].values()]
            self.assertEqual(sum(v[0] for v in counts), 11200)
            self.assertEqual(sum(v[1] for v in counts), n)
        self.assertEqual(
            {
                (r["seat"], r["level"])
                for r in data["before"]["rows"]
                if any(v[1] for v in r["metrics"].values())
            },
            {(3, 2), (4, 2)},
        )
        x = receipt("cycle.json")
        y = receipt("spot.json")
        self.assertFalse(x["elapsed"]["rankEligible"])
        self.assertAlmostEqual(
            sum(x["elapsed"]["times"].values()), x["elapsed"]["wall"], places=3
        )
        self.assertEqual(x["elapsed"]["boardProof"], x["board"]["passes"][3]["proof"])
        self.assertEqual(
            x["board"]["passes"][2]["proof"], x["board"]["passes"][3]["proof"]
        )
        self.assertLess(x["board"]["oldMaxError"], 2e-8)
        self.assertEqual(
            [r["proof"] for r in y["records"]],
            [r["proof"] for r in receipt("drill.json")["records"]],
        )
        self.assertEqual(sum(r["reuse"] for r in y["records"]), 10)
        self.assertTrue(all(r["reuse"] == (r["level"] < 3) for r in y["records"]))
        self.assertEqual(len(receipt("reprints.json.xz")["onlyUA"]["actors"]), 5)

    def test_different_subjects_and_early_saves(self):
        data = receipt("observer.json")
        b, c = data["ids"]
        rows = {
            (i, v, m, s): list(map(Fraction, q)) for i, v, m, s, *q in data["values"]
        }
        self.assertEqual(len(rows), 96)
        self.assertGreater(
            rows[b, 1, "square", "reach"][0], rows[b, 2, "square", "reach"][0]
        )
        self.assertEqual(rows[b, 0, "square", "reach"], rows[b, 2, "square", "reach"])
        self.assertGreater(
            rows[c, 1, "square", "observerFalls"][1],
            rows[c, 0, "square", "observerFalls"][1],
        )
        for m in ("alternating", "square"):
            self.assertEqual(rows[c, 2, m, "spentBonus"], rows[c, 3, m, "spentBonus"])
        self.assertEqual(receipt("freedom.json")["checks"], 1080)


class VerifiedBytes(unittest.TestCase):
    def test_once_and_no_stale_receipt(self):
        with tempfile.TemporaryDirectory() as home:
            body = {"unit/z": b"abc", "entry": b"xyz"}
            inventory = json.dumps({k: mirror.key(v) for k, v in body.items()}).encode()
            root = Path(home).resolve() / mirror.key(inventory)
            (root / "unit").mkdir(parents=True)
            (root / "manifest.json").write_bytes(inventory)
            for k, v in body.items():
                (root / k).write_bytes(v)
            original = Path.read_bytes
            calls = Counter()

            def counted(p):
                calls[p] += 1
                return original(p)

            with patch.object(Path, "read_bytes", counted):
                self.assertEqual(list(read_edition(root).items()), list(body.items()))
            self.assertEqual(list(calls.values()), [1, 1, 1])
            (root / "entry").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                read_edition(root)
            (root / "entry").write_bytes(b"xyz")
            (root / "other").touch()
            with self.assertRaises(ValueError):
                read_edition(root)
            (root / "other").unlink()
            (root / "alias").symlink_to(root / "unit", target_is_directory=True)
            with self.assertRaises(ValueError):
                read_edition(root)

    def test_fixed_vector_address_and_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            with sqlite3.connect(p / "index.db") as db:
                db.execute("CREATE TABLE coordinate(layout)")
                db.executemany(
                    "INSERT INTO coordinate VALUES (?)",
                    [(i,) for i in range(1, 5) for _ in range(129)],
                )
                db.execute(
                    "CREATE TABLE level_basis(subject,level,environment,team,layout,values_f64le)"
                )
                row = struct.pack("<129d", *range(129))
                db.executemany(
                    "INSERT INTO level_basis VALUES (?,?,?,?,?,?)",
                    [(1, 1, 0, 0, 1, row), (1, 2, 1, 1, 3, row), (2, 20, 0, 0, 2, row)],
                )
            db.close()
            path, meta = vectors.build(p / "index.db", p / "pack", share=True)
            self.assertEqual(meta["stored"], 1)
            self.assertEqual(vectors.verified(path, meta, p / "index.db"), 3)
            with vectors.Reader(path, meta["source"], meta["sha256"]) as r:
                self.assertEqual(r.values(1, 2, 1, 1)[0], 3)
                for k in [(1, 1, 0, 1), (1, 0, 0, 0), (3, 1, 0, 0), (True, 1, 0, 0)]:
                    with self.assertRaises(KeyError):
                        r.blob(*k)
            with self.assertRaises(ValueError):
                vectors.Reader(path, "0" * 64, meta["sha256"])
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises(ValueError):
                vectors.Reader(path, meta["source"], meta["sha256"])

    def test_outage_and_backpressure(self):
        gate, held = Event(), Event()

        class Fake:
            def __init__(self):
                self.items = {}

            def put(self, k, b):
                held.set()
                if not gate.wait(5):
                    raise AssertionError
                self.items[k] = b

            def get(self, k, limit):
                return self.items.get(k, b"bad")

        backend = Fake()
        with tempfile.TemporaryDirectory() as root:
            with mirror.Mirror(root, backend, limit=80, reserve=0, concurrency=1) as s:
                a, first = s.save(b"one")
                try:
                    self.assertTrue(held.wait(3))
                    b, pending = s.save(b"two")
                    self.assertIsNone(pending)
                    self.assertEqual(s.local(a), b"one")
                finally:
                    gate.set()
                self.assertEqual(first.result(), a)
            with mirror.Mirror(root, backend, reserve=0) as s:
                self.assertEqual(s.pending(), [b])
                self.assertEqual(s.retry(b).result(), b)
            with mirror.Mirror(Path(root) / "another", backend, reserve=0) as s:
                self.assertEqual(s.prefetch(b).result().read_bytes(), b"two")
                with self.assertRaises(ValueError):
                    s.prefetch(mirror.key(b"absent")).result()
                with self.assertRaises(ValueError):
                    s.local("../index")
            with mirror.Mirror(Path(root) / "off", reserve=0) as s:
                self.assertEqual(s.save(b"one"), (a, None))
                self.assertEqual(s.pending(), [])
            with (
                mirror.Mirror(Path(root) / "full", reserve=1 << 60) as s,
                self.assertRaises(OSError),
            ):
                s.save(b"test")
        with self.assertRaises(ValueError):
            mirror.Endpoint("http://example.invalid")
        self.assertEqual(
            mirror.Endpoint("https://example.invalid:8482/x").server.port, 8482
        )


class Performance(unittest.TestCase):
    def test_hosts_and_rechecks(self):
        d = receipt("runs.json.xz")
        for k, h in d.items():
            a = h["host"]
            m = a["mine"]
            b = h["blocks"]
            v = h["updates"]
            self.assertEqual(m["proof"], b["original"])
            self.assertEqual(v["reference"], m["proof"])
            tests = v["verification"]["cases"]
            self.assertGreater(tests["hidden-by-faster-helper"]["rows"], 0)
            self.assertEqual(tests["weight"]["measurements"][0][2], 0)
            self.assertEqual(tests["all-helpers"]["measurements"][0][4], 0)
            self.assertEqual(b["sizes"], [3260160, 346764])
            self.assertEqual(a["convoy"]["events"], 62484)
            self.assertEqual({r["count"] for r in h["town"]["results"]}, {384})
            self.assertEqual({r[4] for r in v["rows"]}, {327560, 72468})
            self.assertEqual(len(m["results"]), 60 if k == "A16" else 40)
        for comp, name in [("host", "node"), ("town", "proof"), ("blocks", "packed")]:
            self.assertEqual(d["A16"][comp][name], d["B8"][comp][name])
        self.assertEqual(
            d["A16"]["host"]["mine"]["sources"], d["B8"]["host"]["mine"]["sources"]
        )
        self.assertEqual(
            d["A16"]["updates"]["verification"]["cases"]["helper"]["proof"],
            d["B8"]["updates"]["verification"]["cases"]["helper"]["proof"],
        )
        self.assertEqual(len(receipt("vault.json")["rows"]), 104)
        for name in ("seeds", "follow"):
            rows = receipt(name + ".json")["rows"]
            self.assertEqual(len(rows), 384)
            self.assertEqual(len({x["seed"] for x in rows}), 32)
            self.assertEqual(
                len({(x["lane"], x["seed"], x["role"], x["side"]) for x in rows}), 384
            )
            if name == "follow":
                self.assertEqual(sum(x["reopened"] for x in rows), 372)
                self.assertEqual(len({x["seed"] for x in rows if x["faces"]}), 32)
        self.assertEqual(receipt("action.json")["kernels"]["js"]["roleCalls"], 64328)

    @unittest.skipUnless(
        shutil.which("g++") and shutil.which("node") and sys.platform == "linux",
        "Linux native pair",
    )
    def test_compiled(self):
        from tools.adventure_structures import mine_input, updates

        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            source = root / "mine.txt"
            source.write_bytes(mine_input.raw())
            proof = receipt("runs.json.xz")["A16"]["host"]["mine"]["proof"]
            for k in ("mine", "factor", "delta"):
                subprocess.run(
                    [
                        "g++",
                        "-std=c++17",
                        "-O2",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-pthread",
                        str(TOOLS / (k + ".cpp")),
                        "-o",
                        str(root / k),
                    ],
                    check=True,
                )
            data = root / "output"
            for cmd in [
                ["node", str(TOOLS / "mine.mjs")],
                [root / "mine"],
                [root / "factor"],
            ]:
                args = ["full", "auto"] if cmd[0] == root / "factor" else []
                subprocess.run(
                    [*cmd, "1", "1", source, data, *args],
                    check=True,
                    capture_output=True,
                )
                self.assertEqual(mirror.key(data.read_bytes()), proof)
            self.assertEqual(mine_input.verify(data.read_bytes()), 203760)
            report = updates.experiment(
                source, root / "delta", root / "mine", root, root / "factor"
            )
            self.assertEqual(report["cases"]["new-observable"]["rows"], 1)
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run(
                    [root / "factor", "0", "1", source, data, "full", "auto"],
                    capture_output=True,
                    check=True,
                )


if __name__ == "__main__":
    unittest.main()
