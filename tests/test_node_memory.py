"""Synthetic pressure only. No test allocates the modeled bytes."""

from pathlib import Path
import tempfile, unittest, json
from unittest.mock import Mock, patch
from concurrent.futures import ThreadPoolExecutor
from strength import node_memory as mem

G = mem.GiB
M = mem.MiB


class Capacity(unittest.TestCase):
    def test_expected_start_is_not_a_minimum_or_an_extra_reserve(self):
        for size, opening, minimum, limit in [
            (16, 6, 2, 4),
            (32, 9.6, 3.2, 6.4),
            (64, 19.2, 6.4, 12.8),
        ]:
            settings = mem.Limits()
            self.assertAlmostEqual(settings.expected(size * G) / G, opening)
            self.assertAlmostEqual(settings.keep(size * G) / G, minimum)
            self.assertAlmostEqual(settings.project(size * G) / G, limit)
            guard = mem.Budget(
                settings, recover=0, reader=lambda: mem.State(size * G, (size - 1) * G)
            )
            self.assertAlmostEqual(guard.poll(M, 99999).allowance / G, limit)
        q = mem.Budget(mem.Limits(), recover=0, reader=lambda: mem.State(16 * G, 5 * G))
        self.assertEqual(q.poll(G, 16).allowance, 3 * G)

    def test_user_choice_is_exactly_one_of_two_policies(self):
        for total, cap, target in [(121, "110 GiB", 11), (96, "90%", 9.6)]:
            obj = mem.Limits(maximum_used=cap)
            self.assertIsNone(obj.expected(total * G))
            self.assertIsNone(obj.project(total * G))
            self.assertAlmostEqual(obj.keep(total * G) / G, target)
            free = 50 * G
            g = mem.Budget(
                obj, recover=256 * M, reader=lambda: mem.State(total * G, free)
            )
            w = g.poll(512 * M, 16)
            self.assertAlmostEqual(w.allowance / G, 50 - target - 0.25)
            self.assertEqual(w.slots, 16)
        with self.assertRaises(ValueError):
            mem.Limits(maximum_used="90%", reserve="10%")
        with self.assertRaises(ValueError):
            mem.Limits(expected_available="5 GiB", maximum_used="90%")
        x = mem.Limits(expected_available="11 GiB", reserve="2 GiB")
        self.assertEqual(x.project(32 * G), 9 * G)
        x = mem.Limits(expected_available="25%", reserve="1 GiB")
        self.assertEqual(x.project(32 * G), 7 * G)

    def test_settings_are_local_and_invalid_units_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "budget.json"
            for bad in ("1", "unlimited", "-1 GiB", "110%", None):
                file.write_text(json.dumps({"memory": {"maximum_used": bad}}))
                with self.assertRaises(ValueError):
                    mem.load(file)
            file.write_text(json.dumps({"memory": {"maximum_used": "8 GiB"}}))
            with patch.dict(mem.os.environ, DND5R_COMPUTE_CONFIG=str(file)):
                self.assertEqual(mem.load().maximum_used, "8 GiB")
            with self.assertRaises(FileNotFoundError):
                mem.load(Path(d) / "missing")

    def test_pending_charge_is_returned_when_already_observed(self):
        state = [mem.State(16 * G, 6 * G)]
        b = mem.Budget(mem.Limits(), recover=0, reader=lambda: state[0])
        self.assertTrue(b.claim("2A", G, 16))
        self.assertEqual(b.poll(G, 16).allowance, 3 * G)
        b.occupied("2A", G)
        state[0] = mem.State(16 * G, 5 * G)
        self.assertEqual(b.poll(G, 16).allowance, 3 * G)
        self.assertTrue(b.claim("2E", G, 16))
        self.assertEqual(b.poll(G, 16).allowance, 2 * G)
        with self.assertRaises(ValueError):
            b.occupied("2A", G + 1)
        b.release("2A")
        self.assertEqual(b.poll(G, 16).promised, G)

    def test_external_pressure_drains_before_gradual_recovery(self):
        reader = Mock(return_value=mem.State(16 * G, 7 * G))
        b = mem.Budget(mem.Limits(), recover=128 * M, reader=reader, increment=2)
        self.assertTrue(b.claim("parked", 256 * M, 16))
        reader.return_value = mem.State(16 * G, G)
        self.assertEqual(b.poll(128 * M, 16).slots, 0)
        self.assertFalse(b.claim_minimum("new", 128 * M))
        b.release("parked")
        reader.return_value = None
        self.assertEqual(b.poll(128 * M, 16).slots, 0)
        self.assertFalse(b.claim_minimum("low", 128 * M))
        reader.return_value = mem.State(16 * G, 7 * G)
        self.assertEqual([b.poll(128 * M, 16).slots for _ in range(3)], [2, 4, 6])

    def test_fallback_after_gc_and_no_claim_of_freed_bytes(self):
        reader = Mock(return_value=mem.State(16 * G, G))
        clear = Mock()
        b = mem.Budget(mem.Limits(), recover=128 * M, reader=reader)
        with patch.object(mem.gc, "collect", return_value=90000) as collect:
            self.assertTrue(b.claim_minimum("only", 128 * M, release_cache=clear))
            self.assertFalse(b.claim("next", M, 16))
            self.assertFalse(b.claim_minimum("next", 128 * M))
            self.assertEqual(b.reclaims, 1)
            clear.assert_called_once()
            collect.assert_called_once()
        b.release("only")
        reader.return_value = mem.State(16 * G, 64 * M)
        self.assertFalse(b.claim_minimum("bad", 128 * M))
        reader.return_value = mem.State(16 * G, 2 * G, (("private limit", 160 * M),))
        self.assertFalse(b.claim_minimum("low", 128 * M))

    def test_slow_collection_still_has_a_cooldown(self):
        capacity = mem.Budget(
            mem.Limits(), recover=64 * M, reader=lambda: mem.State(16 * G, 1500 * M)
        )
        clock = [0.0]

        def slow():
            clock[0] += 3.0

        def attempt():
            return capacity.recover_capacity(
                400 * M, 1, minimum=256 * M, now=lambda: clock[0]
            )

        with patch.object(mem.gc, "collect", side_effect=slow):
            for _ in range(6):
                self.assertEqual(attempt().state, "minimum")
            self.assertEqual(capacity.reclaims, 1)
            clock[0] += 2.0
            self.assertEqual(attempt().state, "minimum")
            self.assertEqual(capacity.reclaims, 2)

    def test_zero_headroom_never_overrides_explicit_cap(self):
        b = mem.Budget(
            mem.Limits(maximum_used="90%"),
            recover=0,
            reader=lambda: mem.State(32 * G, G),
        )
        self.assertFalse(b.claim_minimum("trial", M))
        self.assertEqual(b.poll(M, 4).slots, 0)

    def test_concurrent_reservations_are_charged_once(self):
        b = mem.Budget(mem.Limits(), recover=0, reader=lambda: mem.State(16 * G, 6 * G))
        with ThreadPoolExecutor(max_workers=4) as w:
            self.assertEqual(sum(w.map(lambda i: b.claim(i, G, 12), range(20))), 4)
        self.assertEqual(b.poll(M, 15).promised, 4 * G)

    def test_nested_limits_and_unknown_memory_pressure(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            leaf = root / "outer" / "inner"
            leaf.mkdir(parents=True)
            for p, used, cap, soft in [
                (leaf, 10, "max", "max"),
                (leaf.parent, 20, 130, 100),
            ]:
                for name, v in [("current", used), ("max", cap), ("high", soft)]:
                    (p / ("memory." + name)).write_text(str(v))
            margins, n = mem.cgroups(leaf, root)
            self.assertEqual((n, min(v for _, v in margins)), (2, 80))
            (leaf / "memory.current").unlink()
            with self.assertRaises(OSError):
                mem.cgroups(leaf, root)
            with (
                patch.object(mem.sys, "platform", "linux"),
                patch.object(mem, "linux", side_effect=OSError),
            ):
                self.assertIsNone(mem.snapshot())


class MinimumQueue(unittest.TestCase):
    def test_serial_preserves_every_input_and_releases_reservations(self):
        from tools.adventure_overlap import permit

        capacity = mem.Budget(
            mem.Limits(), recover=64 * M, reader=lambda: mem.State(16 * G, 1500 * M)
        )
        work = list(range(6))
        calls = []

        def execute(items, n):
            calls.append(n)
            return items

        with patch.object(permit, "physical_cpus", return_value=(1, 3, 5)):
            result = permit.execute(
                work, 3, unit=400 * M, minimum=256 * M, account=capacity, runner=execute
            )
        self.assertEqual(work, result)
        self.assertEqual(calls, [1] * 6)
        self.assertEqual(capacity.grants, {})
        self.assertEqual(capacity.reclaims, 1)

    def test_no_silent_sampling_after_failure(self):
        from tools.adventure_overlap import permit

        e = mem.Budget(
            mem.Limits(maximum_used="90%"),
            recover=64 * M,
            reader=lambda: mem.State(32 * G, 2 * G),
        )
        r = Mock()
        with self.assertRaises(permit.NoCapacity):
            permit.execute([1], 1, unit=300 * M, minimum=256 * M, account=e, runner=r)
        r.assert_not_called()
        self.assertEqual(e.grants, {})
