"""No GPU or local archives are required to validate the queue study."""

from __future__ import annotations
import unittest, json, lzma, hashlib, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from tools.adventure_native import (
    short_queue as queue,
    balance,
    short_report,
    balance_report,
)

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs/work-notes/native-20261229"
U = ROOT / "tools/adventure_native"


def data(key):
    return json.loads(lzma.decompress((D / (key + ".json.xz")).read_bytes()))


class QueueTests(unittest.TestCase):
    def test_ready_only_and_cross_version_boundary(self):
        inputs = {
            "extra0": dict(jobs=[{}, {}], seed=5, trials=2),
            "ticket3": dict(jobs=[{}], seed=5, trials=2),
            "new1": dict(jobs=[{}], seed=5, trials=2),
        }
        jobs, mapping = queue.tickets(list(inputs), inputs, 1, 250)
        self.assertEqual(len(mapping), 4)
        self.assertEqual(queue.take(jobs, 0, 0, 32), (1, 1))
        self.assertEqual(queue.take(jobs, 1, 249999, 32), (1, 0))
        self.assertEqual(queue.take(jobs, 0, 500000, 2), (2, 2))
        groups = queue.partition(jobs)
        self.assertEqual([len(g) for g in groups], [2, 1, 1])
        self.assertEqual(sorted(v.order for g in groups for v in g), [0, 1, 2, 3])
        self.assertEqual(len({g[0].family for g in groups}), 3)

    def test_avoid_late_work_and_preserve_result_order(self):
        prices = {"cpu": {"fast": 1, "slow": 20}, "gpu": {"fast": 10, "slow": 2}}
        q = balance.Queue(["slow", "fast", "slow"], "predict", prices)
        self.assertEqual(q.issue("cpu", 0), 1)
        self.assertEqual(q.issue("gpu", 0), 0)
        self.assertIsNone(q.issue("cpu", 1, ("fast", 1)))
        self.assertEqual(q.issue("gpu", 2, ("slow", 2)), 2)
        self.assertIsNone(q.issue("gpu", 4, ("slow", 2)))
        self.assertIsNone(balance.Queue(["slow"], "predict", prices).issue("cpu", 0))
        with self.assertRaises(ValueError):
            balance.Queue(["unknown"], "predict", prices)
        a = balance.Queue(["slow", "fast"], "specialize", prices)
        self.assertEqual(a.issue("gpu", 0), 0)
        self.assertEqual(a.issue("cpu", 0), 1)

    def test_active_workers_do_not_lose_last_request(self):
        prices = {"cpu": {"fast": 1, "slow": 3}, "gpu": {"fast": 4, "slow": 1}}
        for mode in ("cpu", "gpu", "half", "pull", "predict", "specialize"):
            tasks = ["fast", "slow"] * 350
            q = balance.Queue(tasks, mode, prices)

            def drain(name):
                rows = []
                while (ix := q.issue(name, 1)) is not None:
                    rows.append(ix)
                return rows

            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(
                    sorted(chain.from_iterable(pool.map(drain, ("cpu", "gpu")))),
                    list(range(len(tasks))),
                )

    def test_tail_latency_veto_and_holdout(self):
        a = [dict(total=50, p95=10) for _ in range(8)]
        b = [dict(total=30, p95=50) for _ in range(8)]
        self.assertEqual(queue.select_window(dict(ready=a, wait=b)), "ready")
        for v in b:
            v["p95"] = 10
        self.assertEqual(queue.select_window(dict(ready=a, wait=b)), "wait")
        for v in b[4:]:
            v["total"] = 80
        self.assertEqual(queue.select_window(dict(ready=a, wait=b)), "ready")

    def test_recompute_six_tables_and_link_visual(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            short_report.analyze(D, p)
            balance_report.analyze(D, p)
            self.assertEqual(len(list(p.glob("*.csv"))), 6)
            for table in p.iterdir():
                self.assertEqual(table.read_bytes(), (D / table.name).read_bytes())
            payload = json.loads(
                (D / "queue.html")
                .read_text("utf-8")
                .split("const data=")[1]
                .split(";")[0]
            )
            import csv

            with (p / "session.csv").open() as f:
                sessions = list(csv.DictReader(f))
            with (p / "recheck.csv").open() as f:
                checks = list(csv.DictReader(f))
            for row, host in zip(payload, sessions, strict=True):
                self.assertEqual(
                    row["t"], {k: float(v) for k, v in host.items() if k.endswith("MS")}
                )
                for tag, entry in row["test"].items():
                    saved = next(
                        q
                        for q in checks
                        if q["host"] == host["host"] and q["test"] == tag
                    )
                    self.assertEqual(
                        entry,
                        {
                            k: float(v) if k.endswith("MS") else v
                            for k, v in saved.items()
                        },
                    )

    def test_code_and_workload_verified_separately(self):
        a = data("short")
        b = data("joint")
        for doc in [*a.values(), b["E"]]:
            for name, h in doc["linux16"]["hashes"].items():
                if name.endswith(".json"):
                    continue
                self.assertEqual(hashlib.sha256((U / name).read_bytes()).hexdigest(), h)
        for host in ("linux16", "windows8"):
            self.assertEqual(
                b["D"][host]["proof"]["mix"], b["E"][host]["proof"]["mix4"]
            )
            self.assertEqual(
                b["D"][host]["proof"]["prepare"], b["E"][host]["proof"]["prepare1"]
            )
            self.assertEqual(
                b["E"][host]["proof"]["mix4"], b["E"][host]["proof"]["prepare4"]
            )
        b["E"]["linux16"]["proof"]["mix4"] = "damaged"
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "joint.json.xz").write_bytes(lzma.compress(json.dumps(b).encode()))
            with self.assertRaises(ValueError):
                balance_report.analyze(path, path)
