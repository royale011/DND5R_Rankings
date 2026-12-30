"""Retain only trusted, independent results. Offline checks never allocate the sweep."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from dataclasses import replace

from strength.residency import Scope, Receipts, buffers, per_gib
from tools.adventure_overlap import (
    consumer,
    device_room,
    local_plan,
    outcomes,
    price_tables,
    schedule_tables,
    trace_tables,
    value,
)
from tools.adventure_overlap.receipt_plan import Plan, Price, METHODS

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/work-notes/overlap-20261229"


class Residency(unittest.TestCase):
    def setUp(self):
        self.a = Scope("v1", "rule", "engine", "parties", "thresholds")
        self.b = replace(self.a, decision_policy="different reserves")
        self.proof = hashlib.sha256(b"verified").digest()

    def test_validation_repeats_and_scope_invalidates(self):
        receipts = Receipts(self.a, 4096)
        ask = lambda: receipts.read(self.a, b"member", self.proof, lambda: b"verified")
        self.assertFalse(ask()[1])
        self.assertTrue(ask()[1])
        receipts.resize(0)
        self.assertFalse(ask()[1])
        receipts.reset(self.b)
        with self.assertRaises(ValueError):
            ask()
        with self.assertRaises(ValueError):
            receipts.read(self.b, b"member", self.proof, lambda: b"invalid")
        self.assertEqual(receipts.used, 0)

    def test_intervening_edit_drops_the_in_flight_result(self):
        memo = Receipts(self.a, 4096)

        def race():
            memo.reset(self.b)
            return b"verified"

        with self.assertRaises(ValueError):
            memo.read(self.a, b"job", self.proof, race)
        self.assertEqual(memo.used, 0)
        with self.assertRaises(ValueError):
            memo.read(self.b, b"job", self.proof, lambda: bytearray(b"verified"))

    def test_unknown_or_ambiguous_topology_cannot_admit(self):
        self.assertFalse(buffers(1000, None, 1, 5).eligible)
        discrete = device_room.Device("discrete", 500, 160)
        self.assertFalse(
            device_room.permitted(
                discrete, unified=True, remaining=10000, slots=2, frame=30, reserve=0
            )
        )
        self.assertFalse(
            device_room.permitted(
                discrete, unified=False, remaining=10000, slots=2, frame=30, reserve=101
            )
        )
        self.assertTrue(
            device_room.permitted(
                discrete,
                unified=False,
                remaining=10,
                slots=2,
                held=30,
                frame=30,
                reserve=101,
            )
        )
        self.assertEqual(buffers(20, None, 10, 120, 100, unified=True).host_bytes, 20)
        self.assertFalse(buffers(19, None, 10, 120, 100, unified=True).eligible)
        self.assertIsNone(per_gib(0.1, 0))
        self.assertEqual(per_gib(-1, 1 << 29), -2)

    def test_no_credit_for_retired_cancelled_or_unknown_future_branches(self):
        for kind in METHODS:
            plan = Plan(kind, 20)
            plan.announce("initial", b"one")
            plan.announce("retry", b"one")
            with self.assertRaises(ValueError):
                plan.announce("retry", b"one")
            key, prior = plan.take("initial")
            self.assertIsNone(prior)
            plan.settle(key, True, Price(16, 50, 1, 2))
            with self.assertRaises(ValueError):
                plan.invalidate(key)
            plan.cancel("retry")
            if kind in ("demand", "net"):
                self.assertEqual(plan.used, 0)
            plan.invalidate(key)
            self.assertFalse(plan.live)
            with self.assertRaises(ValueError):
                plan.announce("again", key)
            with self.assertRaises(ValueError):
                plan.settle(key, True, Price(16, 50, 1, 2))
            plan.announce("revised", b"two")
            self.assertEqual(plan.take("revised"), (b"two", None))
            self.assertFalse(plan.pending)

    def test_do_not_count_unavoidable_hit_verification_as_savings(self):
        last = {}
        for arm in ("demand", "net", "gdsf", "lru"):
            cache = Plan(arm, 100)
            for i, price in enumerate((Price(80, 50, 0, 10), Price(80, 100, 4, 100))):
                key = bytes([i])
                cache.announce((i, 0), key)
                cache.announce((i, 1), key)
                new, _ = cache.take((i, 0))
                cache.settle(new, True, price)
            last[arm] = list(cache.live)
            self.assertLessEqual(cache.peak, 100)
        self.assertEqual(last["net"], [bytes([0])])
        for key in ("lru", "demand", "gdsf"):
            self.assertEqual(last[key], [bytes([1])])

    def test_release_depends_on_the_last_live_consumer(self):
        ready = consumer.Ready([0, 1, *range(576, 610)])
        cache = Plan("lru", 1024)
        keys = {k: bytes(str(k), "ascii") for k, p in ready.q}
        prices = {k: Price(800, 400, 0, 10) for k in keys}
        for i in range(2):
            cache.announce(i, keys[i])
            cache.announce((i, 1), keys[i])
            k, _ = cache.take(i)
            cache.settle(k, True, prices[i])
            self.assertEqual(ready.choose(cache, keys, False, False), (i, 0))
            ready.complete(i, 0, keys, prices)
        self.assertEqual(ready.choose(cache, keys, True, True), (1, 1))
        ready = consumer.Ready([0, 1, *range(576, 610)])
        choices = [ready.choose(cache, keys, True, True) for _ in range(9)]
        self.assertEqual(choices[-1], (0, 0))

    def test_loan_cannot_join_changed_role_or_early_choice(self):
        from tools.adventure_overlap.ready import shorten_tail

        r = dict(
            q=dict(aid=True, bed=1, searchAfter=3, guard="a"),
            resume=True,
            modes=["team"],
        )
        block = ["controller", [r]]
        template = [block, ["controller", [dict(r, q=dict(r["q"], bed=2))]]]
        self.assertEqual(len(shorten_tail(template, 1)), 1)
        for other in (
            ["other", [r]],
            ["controller", [dict(r, modes=["parent"])]],
            ["controller", [dict(r, q=dict(r["q"], guard="b"))]],
        ):
            self.assertEqual(shorten_tail([block, other], 1), [block, other])

    def test_keep_depth_one_on_reversal(self):
        rows = [
            dict(
                mode="inline",
                depth=n,
                round=i,
                profiled=False,
                count=256,
                proof="ok",
                first=1,
                total=20 if n == 1 else 10 if i < 3 else 30,
            )
            for n in (1, 2)
            for i in range(6)
        ]
        self.assertEqual(local_plan.candidate(rows, [1, 2], "ok")["slots"], 1)
        self.assertIsNone(local_plan.candidate(rows[1:], [1, 2], "ok"))
        self.assertIsNone(local_plan.candidate(rows, [1, 2], "different"))

    def test_public_clock_and_cost_evidence(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            for script in (trace_tables, value, price_tables, schedule_tables):
                script.report(EVIDENCE, out)
            self.assertEqual(len(list(out.glob("*.csv"))), 12)
            for name in out.glob("*.csv"):
                self.assertEqual(
                    name.read_bytes(), (EVIDENCE / name.name).read_bytes(), name.name
                )
            from tools.adventure_overlap import curve

            curve.report(out, out)
            self.assertEqual(
                (out / "cache.html").read_bytes(),
                (EVIDENCE / "cache.html").read_bytes(),
            )
            source = outcomes.xz(EVIDENCE / "scheduler.json.xz")
            held = outcomes.xz(EVIDENCE / "orders.json.xz")
            self.assertEqual(held["reference"], source["control"]["reference"])
            self.assertEqual(len(held["rows"]), 96)
            self.assertEqual(
                {r["proof"] for r in held["rows"]},
                {source["control"]["rows"][0]["proof"]},
            )
            source["live"]["rows"][0]["objects"] -= 1
            with self.assertRaises(ValueError):
                schedule_tables.long_run(source)
            source["control"]["rows"][0]["batches"][0][1] = 0
            part = outcomes.xz(EVIDENCE / "observations.json.xz")["linux16"]
            with self.assertRaises(ValueError):
                schedule_tables.controls(source, part)
