"""Costed admission for homogeneous independent packets with a registered CPU fallback.

Callers own leases, temperature / power checks, and identity checks for every
request. Unrelated tasks may overlap a boot, but only eligible payloads
are enrolled; a story state does not become an independent numeric packet.
"""

from dataclasses import dataclass
import math

if __package__:
    from .handoff import run, worth_start
else:
    from handoff import run, worth_start


@dataclass(frozen=True)
class Profile:
    signature: str
    cpu: int
    reserve: int
    joint: int
    device: int
    startup: int
    cleanup: int
    verified: bool

    def choose(self, signature, pending, *, delay=0, ready=False, margin=0.1):
        if not signature or signature != self.signature or self.verified is not True:
            return "cpu"
        if type(pending) is not int or pending < 1 or type(ready) is not bool:
            return "cpu"
        if any(
            type(x) not in (int, float) or not math.isfinite(x) or x < 0
            for x in (
                self.cpu,
                self.reserve,
                self.joint,
                self.device,
                self.startup,
                self.cleanup,
                delay,
                margin,
            )
        ):
            return "cpu"
        if min(self.cpu, self.reserve, self.joint, self.device) <= 0 or margin >= 1:
            return "cpu"
        start = 0 if ready else self.startup
        # Use measured *joint* service cost with the submitted workload.
        # The GPU-only alternative must pay the same queue and startup charges.
        best = delay + start + self.cleanup + pending * self.device
        cpu_time = self.cpu * pending
        if not worth_start(
            pending,
            self.reserve,
            self.joint,
            start,
            queue_ns=delay,
            cleanup_ns=self.cleanup,
            margin=0,
        ):
            return "only" if best < (1 - margin) * cpu_time else "cpu"
        done = min(pending, int((delay + start) // self.reserve))
        overlap = start + delay + (pending - done) * self.joint + self.cleanup
        if min(best, overlap) >= (1 - margin) * cpu_time:
            return "cpu"
        # For near ties, a CPU prefix returns a usable result sooner.
        return "only" if best < (1 - margin) * overlap else "overlap"


def dispatch(
    count,
    cpu,
    bootstrap,
    gpu,
    verify,
    *,
    signature,
    profile,
    permitted,
    queue_ns=0,
    hot=False,
    monitor=None,
    on_start=None,
):
    mode = "cpu"
    if permitted is True and isinstance(profile, Profile):
        mode = profile.choose(signature, count, delay=queue_ns, ready=hot)
    # CPU callback's second argument chooses the pool that reserves a core,
    # including the CPU prefix. Restore the full pool on loss of the worker.
    lost = False

    def acquire():
        nonlocal lost
        try:
            return bootstrap()
        except Exception:
            lost = True
            raise

    def process(i, active):
        return cpu(i, active or (mode == "overlap" and not lost))

    results, stats = run(
        count,
        process,
        acquire,
        gpu,
        verify,
        mode=mode,
        warm_ns=profile.device if mode != "cpu" else 1,
        monitor=monitor,
        on_start=on_start,
    )
    return results, stats


def from_record(history, backend, count, kernel):
    """Convert the explicitly supplied benchmark profile for a repeat test.
    This does not grant permission or bypass the live driver check."""
    from statistics import median

    reference = [
        r
        for r in history
        if r["backend"] == backend and r["cores"] == count and r["kernel"] == kernel
    ]
    if len(reference) != 1:
        return None
    v = reference[0]

    def value(variant, metric):
        return median(
            metric(r)
            for r in v["rows"]
            if r["variant"] == variant and r["count"] == 1024
        )

    return Profile(
        kernel,
        cpu=value("cpu", lambda r: r["last"] / r["count"]),
        reserve=value("reserve", lambda r: r["qualified"] / max(1, r["cpuBefore"])),
        joint=value(
            "reserve",
            lambda r: (
                (r["last"] - r["qualified"]) / max(1, r["count"] - r["cpuBefore"])
            ),
        ),
        device=value("only", lambda r: (r["last"] - r["qualified"]) / r["count"]),
        startup=value("reserve", lambda r: r["qualified"]),
        cleanup=value("reserve", lambda r: r["total"] - r["last"]),
        verified=all(
            r["fault"] is None and r["cpu"] + r["gpu"] == r["count"] for r in v["rows"]
        ),
    )
