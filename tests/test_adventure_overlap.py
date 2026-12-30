"""No GPU or attached archives required. Test ordering, late admission and failover."""

from dataclasses import replace
import json, lzma, tempfile, unittest, threading, hashlib
from pathlib import Path
from strength.adventure.validation import encode
from strength.physical_workers import Job
from tools.adventure_overlap import (
    dispatch_ready as admission,
    supervisor,
    check_admission,
    handoff,
    outcomes,
    regroup,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/work-notes/overlap-20261229"
TOOLS = ROOT / "tools/adventure_overlap"


class Lease:
    def __init__(self):
        self.closed = 0

    def close(self):
        self.closed += 1


def verify(i, x):
    return x == ("approved", i)


def answer(i):
    return ("approved", i)


class Handoff(unittest.TestCase):
    def test_no_launch_on_short_unknown_or_busy(self):
        p = admission.Profile("day", 100, 110, 25, 35, 450, 10, True)
        self.assertEqual(p.choose("day", 3), "cpu")
        self.assertEqual(p.choose("day", 30), "overlap")
        self.assertEqual(p.choose("day", 3, ready=True), "overlap")
        self.assertEqual(replace(p, joint=95).choose("day", 30), "only")
        self.assertEqual(p.choose("day", 30, delay=2500), "cpu")
        for v in (
            replace(p, verified=False),
            replace(p, signature="unknown"),
            replace(p, joint=float("nan")),
            replace(p, startup=-1),
        ):
            self.assertEqual(v.choose("day", 30), "cpu")
        for permit, size in [(False, 30), (True, 2)]:
            r, s = admission.dispatch(
                size,
                lambda i, small: answer(i),
                lambda: self.fail("unexpected GPU"),
                None,
                verify,
                signature="day",
                profile=p,
                permitted=permit,
            )
            self.assertEqual(s["mode"], "cpu")
            self.assertEqual(r, list(map(answer, range(size))))

    def test_cpu_finishes_during_setup_and_close_is_charged(self):
        period = threading.Event()
        release = Lease()

        # The last claim has already left the queue. No device may reclaim it.
        def boot():
            if not period.wait(3):
                raise TimeoutError()
            return release

        def cpu(i, ready):
            if i == 6:
                period.set()
            return answer(i)

        r, t = handoff.run(7, cpu, boot, None, verify, warm_ns=1)
        self.assertEqual(
            (t["cpu"], t["gpu"], t["skipped"], t["retried"]), (7, 0, "drained", 0)
        )
        self.assertEqual(r, list(map(answer, range(7))))
        self.assertEqual(release.closed, 1)
        self.assertGreaterEqual(t["total"], t["closed"])

    def test_overlap_only_after_qualification(self):
        began = threading.Event()
        arrived = threading.Event()
        release = Lease()

        def boot():
            if not began.wait(3):
                raise TimeoutError()
            return release

        def cpu(i, active):
            if i == 0:
                self.assertFalse(active)
                began.set()
                self.assertTrue(arrived.wait(3))
            return answer(i)

        def execute(lease, i):
            if lease is not release or not began.is_set():
                raise RuntimeError("wrong lease")
            arrived.set()
            return answer(i)

        r, t = handoff.run(16, cpu, boot, execute, verify, warm_ns=1)
        self.assertEqual(t["fault"], None)
        self.assertEqual(t["remaining"], 15)
        self.assertGreater(t["gpu"], 0)
        self.assertEqual(t["cpu"] + t["gpu"], 16)
        self.assertEqual(r, list(map(answer, range(16))))
        self.assertEqual((release.closed, t["retried"]), (1, 0))

    def test_existing_cpu_claim_finishes_before_handover(self):
        ongoing, ready = threading.Event(), threading.Event()

        def boot():
            if not ongoing.wait(3):
                raise TimeoutError()
            return Lease()

        def cpu(i, joint):
            self.assertEqual(i, 0)
            ongoing.set()
            self.assertTrue(ready.wait(3))
            return answer(i)

        def gpu(obj, i):
            ready.set()
            return answer(i)

        result, stats = handoff.run(
            12, cpu, boot, gpu, verify, warm_ns=1, mode="handover"
        )
        self.assertEqual(result, list(map(answer, range(12))))
        self.assertEqual((stats["cpu"], stats["gpu"], stats["remaining"]), (1, 11, 11))

    def test_corrupt_result_rejects_whole_device_run(self):
        used = []
        lease = Lease()

        def accelerator(obj, i):
            return "bad" if i == 3 else answer(i)

        def cpu(i, active):
            used.append(i)
            return answer(i)

        r, t = handoff.run(
            8, cpu, lambda: lease, accelerator, verify, warm_ns=1, mode="only"
        )
        self.assertEqual(used, list(range(8)))
        self.assertGreaterEqual(t["first"], t["closed"])
        self.assertEqual(r, list(map(answer, range(8))))
        self.assertEqual(
            (t["fault"], t["discarded"], t["retried"], t["gpu"]),
            ("InvalidResult", 3, 8, 0),
        )
        self.assertEqual(lease.closed, 1)

    def test_unavailable_device_and_cpu_hard_failure(self):
        def absent():
            raise RuntimeError("offline")

        r, t = handoff.run(
            4, lambda i, on: answer(i), absent, None, verify, warm_ns=1, mode="serial"
        )
        self.assertEqual(r, list(map(answer, range(4))))
        self.assertEqual(t["fault"], "RuntimeError")
        with self.assertRaises(handoff.InvalidResult):
            handoff.run(
                3, lambda i, on: "wrong", absent, None, verify, warm_ns=1, mode="cpu"
            )

    def test_context_close_failure_cannot_leak_success(self):
        class Bad(Lease):
            def close(self):
                raise RuntimeError("hardware lost")

        _, t = handoff.run(
            4,
            lambda i, on: answer(i),
            Bad,
            lambda _, i: answer(i),
            verify,
            warm_ns=1,
            mode="only",
        )
        self.assertEqual((t["discarded"], t["retried"], t["gpu"]), (4, 4, 0))

    def test_no_ignored_final_claim_under_load(self):
        for mode in ("cpu", "overlap", "serial", "only"):
            r, t = handoff.run(
                257,
                lambda i, on: answer(i),
                Lease,
                lambda _, i: answer(i),
                verify,
                warm_ns=3,
                mode=mode,
            )
            self.assertEqual(r, list(map(answer, range(257))))
            self.assertEqual(t["cpu"] + t["gpu"], 257)
            self.assertEqual(t["retried"], 0)

    def test_slow_start_invalidates_only_the_bound_profile(self):
        profile = admission.Profile("same", 100, 105, 12, 20, 400, 5, True)
        service = supervisor.Supervisor(profile)
        changed = dict(
            mode="overlap", qualified=705, readyStart=5, count=100, total=2600
        )
        self.assertIsNone(service.assess("different", changed))
        self.assertEqual(service.assess("same", changed), "startup")
        for i in range(2):
            output, info = service.execute(
                100,
                lambda j, active: answer(j),
                lambda: self.fail("stale estimate used"),
                None,
                verify,
                signature="same",
                permitted=True,
            )
            self.assertEqual((info["mode"], info["invalidated"]), ("cpu", "startup"))
            self.assertEqual(len(output), 100)

    def test_device_failure_or_drained_queue_disables_reuse(self):
        p = admission.Profile("profile", 4, 4, 3, 1, 2, 1, True)
        self.assertEqual(
            supervisor.observe(p, dict(fault="InvalidResult")), "verification"
        )
        rec = dict(mode="overlap", qualified=2, readyStart=0, count=10, total=40)
        self.assertEqual(supervisor.observe(p, dict(rec, skipped="drained")), "late")
        self.assertEqual(supervisor.observe(p, dict(rec, count=40, total=600)), "wall")
        self.assertIsNone(supervisor.observe(p, rec))


class Cut(unittest.TestCase):
    def job(self, i, **kwargs):
        request = dict(
            seed=12,
            level=9,
            lane="square",
            retry=26,
            bed="check",
            aid="turn",
            searchAfter=3,
            role="same",
        )
        request.update(kwargs)
        args = encode(
            [dict(modes=["team", "parent"], q=request, folder=f"out{i}", resume=True)]
        ).decode()
        return Job(str(i), ["node", "stage", "verified-v1", args], timeout=120)

    def test_only_unread_parameters_may_change(self):
        a = self.job(1)
        b = self.job(2, aid="both", searchAfter=4, bed="finish")
        jobs = regroup.groups([a, b], 8)
        self.assertEqual([len(json.loads(j.argv[-1])) for j in jobs], [2, 2])
        self.assertEqual(len(regroup.groups([a, b], 1)), 4)
        for alt in (
            self.job(3, seed=23),
            self.job(4, lane="alternating"),
            self.job(5, role="new"),
            self.job(6, retry=42),
            replace(b, env={"CHECK": "yes"}),
            replace(b, cwd="elsewhere"),
            replace(b, timeout=14),
        ):
            self.assertEqual(len(regroup.groups([a, alt], 7)), 4)

    def test_manifest_requests_are_not_collapsed(self):
        original = [self.job(i) for i in range(11)]
        rows = regroup.commands(original, 4, reverse=True)
        self.assertEqual([len(json.loads(r.argv[-1])) for r in rows], [4, 4, 3])
        self.assertEqual(
            [t["folder"] for r in rows for t in json.loads(r.argv[-1])],
            [f"out{i}" for i in reversed(range(11))],
        )
        with self.assertRaises(ValueError):
            regroup.commands(original, 0)
        with self.assertRaises(ValueError):
            regroup.groups(original, -1)

    def test_public_proofs_and_reject_lost_event(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            outcomes.report(EVIDENCE, out)
            for name in ("admission.csv", "routes.csv", "together.csv"):
                self.assertEqual(
                    (out / name).read_bytes(), (EVIDENCE / name).read_bytes()
                )
            doc = outcomes.xz(EVIDENCE / "timings.json.xz")
            self.assertEqual(
                doc["boot"]["followup"]["linux16"]["hashes"]["handoff.py"],
                "2bfab2e9c507367e0a81cd63bf1f5bc3fd31ca6582925373fec0857db3747e93",
            )
            active = outcomes.xz(EVIDENCE / "pipelines.json.xz")["switch"]
            check_admission.report(EVIDENCE, out)
            self.assertEqual(
                (EVIDENCE / "active.csv").read_bytes(),
                (out / "active.csv").read_bytes(),
            )
            for k in ("handoff.py", "cold.py", "dispatch_ready.py"):
                self.assertEqual(
                    hashlib.sha256((TOOLS / k).read_bytes()).hexdigest(),
                    active["linux16"]["hashes"][k],
                )
            doc["court"]["courtReverse"]["report"]["count"] -= 1
            (out / "timings.json.xz").write_bytes(lzma.compress(encode(doc)))
            with self.assertRaises(ValueError):
                outcomes.report(out, out)

    def test_incomplete_numeric_role_cannot_publish(self):
        doc = outcomes.xz(EVIDENCE / "timings.json.xz")
        doc["boot"]["initial"]["windows8"]["rows"][0]["cpu"] -= 1
        with self.assertRaises(ValueError):
            outcomes.boot_rows(doc["boot"])
