"""Fixed external demand; only already-ready work can be reordered.

This is a control workload of public rechecks with independent numerical
packets attached. It never enters the game policy or pretends a file audit
creates in-game dice. Each audit and each compatible block is counted once.
"""

from __future__ import annotations
from collections import deque, OrderedDict, Counter
import hashlib, gzip, sys, json, shutil, heapq, time, gc
from pathlib import Path
from time import perf_counter_ns as tick
from statistics import median

MiB = 1 << 20


def require(ok, why):
    if not ok:
        raise ValueError(why)


def encode(doc):
    return json.dumps(
        doc, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


if __package__:
    from .receipt_plan import Plan
else:
    from receipt_plan import Plan


def initial(layout):
    first = list(range(384, 576))
    second = list(range(576, 680))
    if layout == "source":
        return first + second
    if layout != "mixed":
        raise ValueError(layout)
    # No future costs, score or outcomes. Interleave whole pairs deterministically.
    return sorted(
        first + second, key=lambda i: (hashlib.sha256(str(i // 2).encode()).digest(), i)
    )


class Ready:
    """Queue of real consumers. Bound overtaking by forcing the oldest every ninth take."""

    def __init__(self, ids, aware=True):
        self.aware = aware
        self.q = OrderedDict(((j, 0), None) for j in ids)
        self.second = deque((j, 0) for j in ids if aware and j >= 576)
        self.release = []
        self.streak = 0
        self.causes = Counter()
        self.firsts = set()

    def complete(self, j, p, keys, prices):
        if p == 0:
            self.firsts.add(j)
            if (j ^ 1) in self.firsts:
                for k in (j & ~1, j | 1):
                    self.q[k, 1] = None
                    cost = prices[k]
                    if self.aware:
                        heapq.heappush(
                            self.release, (-cost.size / max(1, cost.verify), k)
                        )

    def choose(self, cache, keys, aware, short):
        cause = "fifo"
        job = None
        if aware and self.streak < 8:
            if aware != "feed" and cache.used * 4 >= cache.limit * 3:
                while self.release:
                    _, k = heapq.heappop(self.release)
                    if (
                        (k, 1) in self.q
                        and keys[k] in cache.live
                        and cache.refs[keys[k]] == 1
                    ):
                        job = (k, 1)
                        cause = "last"
                        break
            if aware != "last" and job is None and short:
                while self.second:
                    candidate = self.second.popleft()
                    if candidate in self.q:
                        cause = "feed"
                        job = candidate
                        break
        if job is None:
            self.streak = 0
            job = next(iter(self.q))
        else:
            self.streak += 1
        del self.q[job]
        self.causes[cause] += 1
        return job


def resident(key="RssAnon:"):
    report = Path("/proc/self/status").read_text().splitlines()
    return next(int(line.split()[1]) * 1024 for line in report if line.startswith(key))


def workload(
    schedule,
    method,
    mib,
    layout,
    source,
    index,
    prices,
    worker,
    submit,
    mean_frame,
    guard,
    monitor,
):
    # Eligible jobs request four consecutive sealed frames. The input of
    # each packet is ready only after this control's upstream audit passes.
    heat = 0
    start_rss = resident()
    start = tick()
    high = start_rss
    ids = initial(layout)
    keys = {i: index[i][0] + index[i][1] for i in ids}
    cache = Plan(method, mib * MiB)
    todo = Ready(ids, schedule)
    for j in ids:
        for phase in (0, 1):
            cache.announce((j, phase), keys[j])
    recent = {j: prices[j].compressed + prices[j].verify for j in ids}
    ticket = reservation = None
    pending = deque()
    idle = start
    pauses = totalwait = elapsed = stage = 0
    dispatch = []
    timing = []
    queued_ns = []
    ready_ns = {}
    events = []
    hits = held_last = returned = 0
    proof = []
    first = None

    scheduler = tick() - start
    while todo.q or pending or ticket:
        a = tick()
        if ticket is not None and (ticket.done() or not todo.q):
            served, begin, end, first_value, seal = ticket.result(timeout=10)
            require(served == reservation, "misrouted device result")
            timing.append([list(served), begin - start, end - start, first_value, seal])
            totalwait += sum(begin - ts for _, ts in dispatch)
            queued_ns.extend(begin - ts for _, ts in dispatch)
            elapsed = end - begin
            mean_frame = elapsed / len(reservation)
            idle = end
            ticket = None
        if pending and ticket is None:
            dispatch = [pending.popleft() for _ in range(min(len(pending), 16))]
            reservation = tuple(j for j, _ in dispatch)
            stage = tick()
            pauses += stage - idle
            ticket = worker.submit(submit, reservation)
        scheduler += tick() - a if todo.q else 0
        if not todo.q:
            continue
        mark = tick()
        # Only the current device lease, its waiting list and previously
        # measured costs are visible. Never delay submission for another job.
        while todo.second and todo.second[0] not in todo.q:
            todo.second.popleft()
        slack = stage + mean_frame * len(reservation) - mark if ticket else 0
        short = bool(todo.second) and (
            not ticket
            or not pending
            or (len(pending) < 16 and recent[todo.second[0][0]] <= slack)
        )
        j, p = todo.choose(cache, keys, schedule, short)
        token, data = cache.take((j, p))
        scheduler += tick() - mark
        require(token == keys[j], "unrelated context")
        hit = data is not None
        if not hit:
            data = gzip.decompress((source / f"{j}.gz").read_bytes())
        code = hashlib.sha256(data).digest()
        require(code == index[j][1], "reject the trial")
        proof.append((j, p, code.hex()))
        if first is None:
            first = tick() - start
        mark = tick()
        before = cache.used
        cache.settle(token, data, prices[j])
        del data
        if hit and not cache.refs[token]:
            held_last += prices[j].size
            returned += max(0, before - cache.used)
        if hit:
            hits += 1
        todo.complete(j, p, keys, prices)
        if j >= 576 and p == 0:
            ready_ns[j] = tick() - start
            pending.append((j, start + ready_ns[j]))
        events.append((j, p, int(hit)))
        scheduler += tick() - mark
        if len(events) % 64 == 0:
            high = max(high, resident())
            heat = max(heat, monitor())
            require(guard.poll(1, 2).allowance > 0, "pressure")
    require(
        not cache.pending
        and len(proof) == 592
        and len(set(proof)) == 592
        and sorted(k for t in timing for k in t[0]) == list(range(576, 680)),
        "wrong coverage",
    )
    digest = hashlib.sha256(encode(sorted(proof))).hexdigest()
    high = max(high, resident())
    end = tick()
    record = dict(
        wall=end - start,
        first=first,
        peak=cache.peak,
        methods=dict(todo.causes),
        hits=hits,
        lastEligible=held_last,
        retired=returned,
        policy=scheduler,
        trace=events,
        batches=timing,
        hostIdle=pauses,
        queueWait=totalwait,
        releases=sorted(ready_ns.items()),
        p95Wait=sorted(queued_ns)[98],
        proof=digest,
        peakC=heat,
        peakAnon=high,
        openingAnon=start_rss,
    )
    del cache
    record["afterAnon"] = resident()
    return record


# Start from the already accepted portable workload. These are controlled
# dependencies, exclusively for queueing research, never natural player rates.
ARMS = {
    "A": ("lru", False),
    "B": ("demand", False),
    "C": ("lru", True),
    "D": ("demand", True),
    "feed": ("demand", "feed"),
    "last": ("demand", "last"),
}


def execute(kit, prices_file, source, disk, out):
    from turnover import run
    from price_tables import validate, PROOFS

    calibrated = json.loads(prices_file.read_bytes())
    credits = hashlib.sha256(encode(calibrated)).hexdigest()
    index, prices = validate(calibrated, PROOFS[0])
    require(
        not source.is_symlink()
        and source.resolve().is_relative_to(Path.home() / ".cache"),
        "use staged public files",
    )

    def trial(context, worker, guard, monitor, cpus, out, start, built, opened):
        import resource

        initial = [resource.getrusage(0).ru_maxrss * 1024, resident("VmHWM:")]
        from pipeline import measure, pin

        require(guard.claim("audit", 128 * MiB, 2), "review memory")
        pin(cpus[0])

        def submit(ready):
            pin(cpus[-1])
            begin = tick()
            report = measure(context, 2, 4 * len(ready), "native", 0, profiled=False)
            end = tick()
            require(
                report["count"] == 4 * len(ready)
                and max(report["peakBytes"], resident("VmHWM:")) <= 1024 * MiB,
                (
                    "bad aggregate",
                    report["peakBytes"],
                    report["count"],
                    len(ready),
                    resident(),
                ),
            )
            return ready, begin, end, report["first"], report["proof"]

        periods = []
        for _ in range(3):
            ready, a, b, _, _ = worker.submit(submit, tuple(range(8))).result(timeout=5)
            periods.append((b - a) / len(ready))
        warm = tick()
        data = []
        for k in range(4):
            for layout in ("source", "mixed") if k % 2 == 0 else ("mixed", "source"):
                for m in (2, 32) if k % 2 == 0 else (32, 2):
                    arms = list("ABCD")
                    for sequence in (
                        arms[k:] + arms[:k],
                        (["feed", "last"] if k % 2 == 0 else ["last", "feed"]),
                    ):
                        for arm in sequence:
                            policy, aware = ARMS[arm]
                            wait = tick()
                            while monitor() > 73 and tick() - wait < 40_000_000_000:
                                time.sleep(1)
                            initial_c = monitor()
                            require(
                                initial_c < 82
                                and shutil.disk_usage(disk).free > 301 << 30,
                                "device limits",
                            )
                            gc.collect()
                            cooling = tick() - wait
                            row = workload(
                                aware,
                                policy,
                                m,
                                layout,
                                source,
                                index,
                                prices,
                                worker,
                                submit,
                                median(periods),
                                guard,
                                monitor,
                            )
                            row.update(
                                trial=k,
                                layout=layout,
                                arm=arm,
                                mib=m,
                                cool=cooling,
                                beforeC=initial_c,
                                afterC=monitor(),
                            )
                            data.append(row)
                print(k, layout, len(data), flush=True)
        require(len({e["proof"] for e in data}) == 1, "different tests")
        (out / "scheduling.json").write_bytes(
            encode(
                dict(
                    rows=data,
                    rankEligible=False,
                    build=built - start,
                    boot=opened - built,
                    ready=warm - opened,
                    prior=credits,
                    memoryAtTrial=initial,
                    memoryAtEnd=[
                        resource.getrusage(0).ru_maxrss * 1024,
                        resident("VmHWM:"),
                    ],
                    reference={
                        str(n): hashlib.sha256(
                            b"".join(row[1] for row in context[5]) * n
                        ).hexdigest()
                        for n in range(1, 17)
                    },
                    predicted=median(periods),
                )
            )
        )

    run(kit, None, None, disk, out, study=trial)


if __name__ == "__main__":
    execute(*map(Path, sys.argv[1:6]))
