"""Fast cross-checks of the archived trials. Full native replays use replay.py."""

import copy
import json
import shutil
import sys
import unittest
from pathlib import Path

import measure
import shelves
import tape

TEST_DIR = Path(sys.argv.pop()) if len(sys.argv) == 2 else measure.PUBLIC


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipts = measure.load_saved(TEST_DIR)

    def test_report(self):
        data, table = measure.compute(self.receipts)
        self.assertEqual(data, measure.read(TEST_DIR / "performance.json"))
        self.assertEqual(table, (TEST_DIR / "scope.csv").read_bytes())
        self.assertEqual((data["slots"], data["new"]), (34, 9))
        self.assertFalse(data["rankEligible"])
        self.assertEqual(data["timing"]["3C"]["unresolved"], 40)
        self.assertEqual(data["timing"]["4E@17"]["unresolved"], 32)
        self.assertEqual(data["timing"]["4E@19"]["restWindows"], 31)
        self.assertEqual(data["timing"]["4C"]["events"], 365568)
        self.assertEqual(data["space"]["remaining"], 150214064)

    def test_missing_wall_and_reference(self):
        for state in (0, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                measure.stats([(4, state, [1.2] * 4)])
        data = copy.deepcopy(self.receipts["prior"]["2A"])
        data[0]["jobs"].pop()
        with self.assertRaises(ValueError):
            measure.recorded("2A", data)

    def test_wrong_price_receipt(self):
        series = copy.deepcopy(self.receipts["bridge"])
        series[1]["batches"][0]["results"][0][3][1] = "0" * 64
        with self.assertRaises(ValueError):
            measure.column(series)

    def test_changing_terminal_even_when_arrival_is_equal(self):
        key = "4E@19"
        series = copy.deepcopy(self.receipts["scripts"][key])
        series[-1]["rows"][0]["events"] = "0" * 64
        with self.assertRaises(ValueError):
            measure.programs(key, series)

    def test_overrun(self):
        key = "4E@19"
        series = copy.deepcopy(self.receipts["scripts"][key])
        g = next(r["diagnostic"] for r in series[1]["rows"] if r["diagnostic"])
        g[0][1] += 1
        with self.assertRaises(ValueError):
            measure.programs(key, series)

    def test_late_action_not_assumed(self):
        trial = copy.deepcopy(self.receipts["cave"])
        for version in trial["cover"]:
            s = next(r["summary"] for r in version["rows"] if r["summary"].get("pending"))
            s["pending"]["free"] -= 6
        with self.assertRaises(ValueError):
            measure.cavern(trial)

    def test_no_score_even_if_matched(self):
        xs = copy.deepcopy(self.receipts["extra"])
        xs["ledgerTry"]["rankEligible"] = True
        with self.assertRaises(ValueError):
            measure.additional(
                self.receipts["prior"], xs, {k: {"candidate": None} for k in measure.FAMILIES}
            )

    def test_restart_bleed(self):
        data = copy.deepcopy(self.receipts["pooled"])
        data["2E"][0]["jobs"][0][-1].reverse()
        with self.assertRaises(ValueError):
            measure.pooled(self.receipts["prior"], self.receipts["extra"], data, {})

    def test_ledger_spacing(self):
        xs = copy.deepcopy(self.receipts["stock"])
        xs[0]["frames"][1][1] -= 1
        with self.assertRaises(ValueError):
            measure.capacity(xs, measure.budget.menu())

    def test_rows_and_bytes(self):
        q = [
            shelves.literals(
                {
                    "test": [i, i % 2, None],
                    "board": {"row": [-i] * 2},
                    "slots": list(range(i % 7)),
                    "name": "海湾",
                }
            )
            for i in range(90)
        ]
        data = shelves.transform(q)
        self.assertEqual(shelves.undo(data), b"\n".join(q))
        for v in ([b'{"case": 0}'], [b'{"x":1,"x":2}'], [b"[1e900]"]):
            self.assertIsNone(shelves.transform(v))
        for v in (
            ["C", shelves.MAX_NODES + 1, 2],
            ["O", [0], [[["a", "a"], []]]],
            ["V", [2], ["J", ["a"]]],
        ):
            with self.assertRaises(ValueError):
                shelves.restore(v)

    @unittest.skipUnless(shutil.which("zstd"), "requires zstd")
    def test_disk_without_canonicalization(self):
        rows = [json.dumps([i, r"\a", None, False], ensure_ascii=False).encode() for i in range(12)]
        buf, _ = tape.pack(rows)
        self.assertEqual(tape.recover(buf), rows)
        for damage in (b"BAD!" + buf[4:], buf[:10] + bytes([buf[10] ^ 255]) + buf[11:]):
            with self.assertRaises(ValueError):
                tape.recover(damage)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("g++"), "optional Linux solver")
    def test_paid_routes(self):
        import compare_walk
        import walk

        engine = walk.Walk(walk.compile_library(), True)
        result = compare_walk.run(engine, 12)
        self.assertEqual(result["cases"], 96)
        self.assertEqual(engine.counters["checked"], 96)
        self.assertIsNone(
            engine.search("square", walk.grid.FLOOR, (-1, -3), 0, False, frozenset(), (4, -7))
        )
        self.assertEqual(engine.counters["fallback"], 1)
        with engine.install():
            self.assertIs(walk.grid.shortest, engine.plan)
            self.assertIs(walk.returning.find, engine.search)
        self.assertIs(walk.grid.shortest, walk.old_step)
        self.assertIs(walk.returning.find, walk.old_rescue)


if __name__ == "__main__":
    unittest.main(verbosity=2)
