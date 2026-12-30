"""Bounded queue model for *ready and independent* numeric requests only."""

from dataclasses import dataclass
from itertools import zip_longest
from math import ceil
from statistics import median
from time import perf_counter_ns, sleep


@dataclass(frozen=True)
class Request:
    order: int
    release: int  # time in ns since the batch opened
    kind: str
    physics: str
    seed: int
    trials: int
    jobs: tuple

    @property
    def key(self):
        return (self.physics, self.kind, self.seed, self.trials)

    @property
    def family(self):
        return self.key[:2]


def tickets(sources, cases, width, gap_us):
    if width <= 0 or width > 128 or gap_us < 0:
        raise ValueError("unsafe bound")
    # Round-robin makes a cross-source queue. No use of the expected answers.
    groups = []
    for label in sources:
        sample = cases[label]
        kind = "ice" if label in ("ticket1", "new0", "new1") else "standard"
        physics = "expanded" if label in ("ticket3", "ticket6") else "official"
        groups.append(
            [(kind, physics, label, i) for i in range(0, len(sample["jobs"]), width)]
        )
    items = []
    lookup = []
    for row in zip_longest(*groups):
        for item in row:
            if item is None:
                continue
            kind, physics, label, start = item
            v = cases[label]
            i = len(items)
            group = tuple(v["jobs"][start : start + width])
            items.append(
                Request(
                    i, 1000 * i * gap_us, kind, physics, v["seed"], v["trials"], group
                )
            )
            lookup.append((label, start, len(group)))
    return items, lookup


def partition(items):
    # Only one executable and one compatible action family in a packet.
    grouped = {}
    for t in items:
        if t.kind not in ("standard", "ice") or not t.jobs:
            raise ValueError("not eligible")
        grouped.setdefault(t.key, []).append(t)
    return list(grouped.values())


def take(items, at, now, limit):
    # Do not inspect the next task's size or type until it is available.
    count = 0
    end = at
    while end < len(items) and items[end].release <= now:
        size = len(items[end].jobs)
        if size > limit:
            raise ValueError("oversized request: run alone or fall back")
        if size + count > limit:
            break
        count += size
        end += 1
        if count == limit:
            break
    return end, count


def stream(items, cap, wait_us, execute):
    if not items or not 0 < cap <= 512 or wait_us < 0:
        raise ValueError("invalid schedule")
    start = perf_counter_ns()
    at = 0
    idle = 0
    done = []
    busy = 0
    waves = 0
    while at < len(items):
        oldest = items[at].release
        now = perf_counter_ns() - start
        if now < oldest:
            sleep((oldest - now) * 1e-9)
            v = perf_counter_ns() - start
            idle += v - now
            now = v
        end, n = take(items, at, now, cap)
        # A fixed age bound. Do not read future arrivals to cut the timer short.
        due = oldest + wait_us * 1000
        if n < cap and now < due:
            sleep((due - now) * 1e-9)
            v = perf_counter_ns() - start
            idle += v - now
            end, n = take(items, at, v, cap)
        if end <= at:
            raise RuntimeError("no progress")
        work = items[at:end]
        t = perf_counter_ns()
        execute(work)
        u = perf_counter_ns()
        busy += u - t
        waves += 1
        done.extend(u - start - r.release for r in work)
        at = end
    stop = perf_counter_ns() - start
    return dict(
        total=stop,
        idle=idle,
        scheduling=stop - idle - busy,
        active=stop - idle,
        first=done[0],
        p50=median(done),
        p95=sorted(done)[ceil(0.95 * len(done)) - 1],
        worst=max(done),
        waves=waves,
    )


def select_window(records, objective="total", baseline="ready"):
    # Require a repeatable saving and protect tail latency against a slightly
    # faster throughput result. This is a research selector, not a rating rule.
    if not records or not all(len(vals) == 8 for vals in records.values()):
        raise ValueError("incomplete trials")
    winner = min(records, key=lambda s: median(v[objective] for v in records[s][:4]))
    if winner == baseline:
        return baseline
    for group in (slice(0, 4), slice(4, 8)):
        before = records[baseline][group]
        after = records[winner][group]
        if (
            median(v[objective] for v in after)
            >= 0.9 * median(v[objective] for v in before)
            or median(v["p95"] for v in after) > 1.1 * median(v["p95"] for v in before)
            or sum(
                v[objective] < u[objective] for u, v in zip(before, after, strict=True)
            )
            <= 2
        ):
            return baseline
    return winner
