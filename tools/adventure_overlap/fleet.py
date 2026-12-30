"""One bounded local pool. Keep original CPU affinity, timeouts and isolation."""

from __future__ import annotations
from collections import deque
import signal
from dataclasses import asdict, replace
from pathlib import Path
import os, time, json, gzip, errno, hashlib, shutil
from concurrent.futures import ThreadPoolExecutor
from strength import physical_workers as phys
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT
from strength.node_memory import Budget, MiB, GiB, load
import chambers, cases, flight, bench, batch
from regroup import groups
from live_vault import cpu
from outcomes import xz

HERE = Path(__file__).resolve().parent
tick = time.perf_counter_ns


def read(path):
    return json.loads(path.read_bytes())


def jobs(work, cache, root, stage, fields):
    # Only checked, independently schedulable encounters. Each sample's
    # order/dependencies remain inside its original JS worker.
    old = xz(ROOT / "docs/work-notes/sight-20261228/returns.xz")["arms"]
    result = {}
    proofs = []
    for tag, package, width in [("2A", "lean", 24), ("3A", "core1", 6)]:
        if tag not in fields:
            continue
        out = root / tag
        out.mkdir()
        tasks = bench.makejobs(
            cache,
            work / package,
            out,
            tag,
            "standard",
            flight.select(tag, "mixed"),
            width,
            False,
            dict(SIGHT_STATS="no", SIGHT_CHECK="no", SIGHT_WAVE="no", SIGHT_LOCAL="no"),
        )
        for i, j in enumerate(tasks):
            result[f"{tag}-{i}"] = j
        proofs.extend((tag, batch.file(out, v[0], v[1]), v[-1]) for v in old[tag])
    src = root / "2E"
    src.mkdir()
    records, _ = cases.library.validate(cache, "2E", cases.branch.CACHE)
    ordered = [i for i, r in enumerate(records) if r["day"] == "2E"]
    launch, _ = cases.build_jobs(cache, stage, src, ordered, "fast")
    channel = root / "transit"
    channel.mkdir()
    for i, j in enumerate(groups(launch, 7)):
        task = f"2E-{i}"
        env = dict(j.env, DND5R_TICKET=task, DND5R_NUMERIC=str(channel))
        for k in range(4):
            os.mkfifo(channel / f"{task}-{k}.pipe", 0o600)
        result[task] = replace(j, env=env)
    require(
        len(result) == 16 * len(fields) and len(ordered) == 52,
        "different task coverage",
    )
    return phys._validate([replace(j, key=k) for k, j in result.items()]), proofs


def confirmed(unit):
    label, path, expected = unit
    raw = gzip.decompress(path.read_bytes())
    require(hashlib.sha256(raw).hexdigest() == expected, "independent result changed")
    return expected


def extra(unit, core):
    # An independent, completed encounter's audit takes over the vacated
    # physical lane. The parked isolate owns all game state and is asleep.
    os.sched_setaffinity(0, {core})
    a = tick()
    result = confirmed(unit)
    return result, a, tick()


def resident(pid):
    try:
        rss = anon = largest = 0
        path = Path("/proc") / str(pid)
        for proc in [
            path,
            *[
                Path("/proc") / kid
                for kid in (path / "task" / str(pid) / "children").read_text().split()
            ],
        ]:
            mem = {
                z.split()[0]: int(z.split()[1]) * 1024
                for z in (proc / "status").read_text().splitlines()
                if z.startswith(("VmRSS:", "RssAnon:", "VmHWM:"))
            }
            rss += mem.get("VmRSS:", 0)
            anon += mem.get("RssAnon:", 0)
            largest += mem.get("VmHWM:", 0)
        return rss, anon, largest
    except (FileNotFoundError, ProcessLookupError):
        return 0, 0, 0


def receipt(packet, submitted, new):
    require(new[:3] == packet and new == cpu(packet), "different unrounded result")
    require(submitted not in ("", "..") and "/" not in submitted, "bad job")
    return new


def reply(pipe, packet, response):
    # The producer opens the read end synchronously. Do not resume a
    # different worker if this one has already failed.
    limit = tick() + 2_000_000_000
    while True:
        try:
            handle = os.open(pipe, os.O_WRONLY | os.O_NONBLOCK)
            break
        except OSError as e:
            if e.errno != errno.ENXIO or tick() >= limit:
                raise
            time.sleep(0.0001)
    try:
        data = encode(
            dict(
                token=packet["token"],
                roomTick=packet["roomTick"],
                hitBy=packet["hitBy"],
                result=response,
            )
        )
        require(
            len(data) < 4096 and os.write(handle, data) == len(data), "incomplete reply"
        )
    finally:
        os.close(handle)


def cool_own_children(workers, monitor):
    # Pause only direct children of our live, contained wrappers. Hold a
    # pidfd throughout so a recycled PID cannot target another process.
    paused = []
    start = tick()
    try:
        for task in workers.values():
            if not task.proc or task.proc.poll() is not None:
                continue
            parent = task.proc.pid
            try:
                kids = (
                    Path(f"/proc/{parent}/task/{parent}/children").read_text().split()
                )
            except (ProcessLookupError, FileNotFoundError):
                continue
            for child in kids:
                fd = None
                try:
                    fd = os.pidfd_open(int(child))
                    meta = dict(
                        x.split(":", 1)
                        for x in Path(f"/proc/{child}/status").read_text().splitlines()
                        if ":" in x
                    )
                    require(
                        int(meta["PPid"]) == parent
                        and int(meta["Uid"].split()[0]) == os.getuid()
                        and task.job.argv[0] == "node"
                        and meta["Name"].strip() in ("node", "node-MainThread")
                        and Path(f"/proc/{child}/exe").samefile(shutil.which("node")),
                        "unexpected worker",
                    )
                    signal.pidfd_send_signal(fd, signal.SIGSTOP)
                    paused.append(fd)
                    fd = None
                except (ProcessLookupError, FileNotFoundError):
                    pass
                finally:
                    if fd is not None:
                        os.close(fd)
        while monitor() > 65:
            require(tick() - start < 90_000_000_000, "temperature not recovering")
            time.sleep(0.25)
    finally:
        for fd in paused:
            try:
                signal.pidfd_send_signal(fd, signal.SIGCONT)
            except ProcessLookupError:
                pass
            finally:
                os.close(fd)
    return tick() - start


def active_trial(
    root,
    joblist,
    papers,
    cores,
    compute,
    submit_numeric,
    monitor,
    mode,
    reservation,
    fault=False,
):
    require(mode in ("day", "world", "park"), "mode")
    channel = root / "transit"
    gates = root / "workers"
    gates.mkdir()
    names = [j.key[:2] for j in joblist]
    checklists = {k: deque(t for t in papers if t[0] == k) for k in set(names)}
    todo = deque(joblist)
    finished = []
    returned = []
    workers = {}
    free = deque(cores)
    byday = mode == "day"
    safety = Budget(load(), recover=256 * MiB)

    # Reserve coordinator and already bounded device runtime as *one*
    # obligation. The OS already accounts for its resident anonymous pages.
    def claim(tag, bytes_):
        return safety.claim(tag, bytes_, 1 + len(cores))

    require(claim("central", GiB), "insufficient operating room")
    high = {tag: reservation.get(tag, 512 * MiB) for tag in set(names)}
    spans = []
    profiles = []
    measures = []
    marks = []
    completion = []
    decisions = []
    observers = {}
    last = 0
    temperatures = []
    cooling = 0
    fallback = 0
    parkedMS = []
    rejections = 0

    def observe():
        nonlocal last, cooling
        start = tick()
        if start - last < 50_000_000:
            return
        last = start
        heat = monitor()
        if heat is not None:
            temperatures.append(heat)
            if heat >= 77:
                cooling += cool_own_children(workers, monitor)
                last = tick()
        # Read actual host and process pressure again at every admission.
        # resident() includes direct children (the lightweight wrappers);
        # use just this process for the centre, avoiding double accounting.
        own = Path("/proc/self/status").read_text()
        summary = {
            r.split()[0]: int(r.split()[1]) * 1024
            for r in own.splitlines()
            if r.startswith(("VmRSS:", "RssAnon:"))
        }
        agg = summary["VmRSS:"]
        safety.occupied("central", min(GiB, summary["RssAnon:"]))
        for slot in workers.values():
            if not slot.proc:
                continue
            total, anon, peak = resident(slot.proc.pid)
            agg += total
            key = slot.job.key
            group = key[:2]
            high[group] = max(high[group], int(peak * 1.25))
            safety.occupied(key, min(anon, safety.grants[key][0]))
        limit = safety.poll(max(high.values()), len(cores) + 1)
        profiles.append(
            (
                agg,
                limit.used,
                limit.free,
                limit.allowance,
                limit.promised,
                limit.slots,
                len(workers),
            )
        )
        if limit.limiter == "unavailable" or limit.free < limit.reserved:
            safety.recover_capacity(
                max(high.values()), 1 + len(cores), minimum=min(high.values())
            )

    def collect(seat):
        nonlocal fallback, rejections
        posted = sorted(channel.glob("*.request"))
        if not posted:
            return
        transfers = []
        active = []
        for path in posted:
            req = read(path)
            jobkey, ordinal = req["token"].rsplit("-", 1)
            require(
                path.stem == req["token"]
                and jobkey in seat
                and int(ordinal) == observers.get(jobkey, 0)
                and int(ordinal) < 4,
                "stale or duplicate receipt",
            )
            observers[jobkey] = int(ordinal) + 1
            slot = seat[jobkey]
            core = slot.cpu
            packet = req["request"]
            require(
                isinstance(req["hitBy"], str) and req["roomTick"] >= 0,
                "unbound decision",
            )
            transfers.append(packet)
            lease = None
            # No new suspended world is admitted here. The same JS stack
            # stays accounted for. A loan permits exactly one small audit.
            if mode == "park" and checklists.get("2A") and "2A" in finished:
                span = safety.poll(4 * MiB, len(cores) + 1 + len(cores))
                if span.slots and span.allowance >= 4 * MiB * (len(active) + 1):
                    lease = auxiliary.submit(extra, checklists["2A"].popleft(), core)
            active.append((path, req, lease, core, tick()))
        before = tick()
        try:
            answers = compute(transfers)
            if fault and not rejections:
                answers[0][-1] ^= 1
            require(len(answers) == len(transfers), "missing GPU result")
            for a, b in zip(answers, transfers, strict=True):
                require(a == cpu(b), "invalid device result")
        except (OSError, RuntimeError, ValueError, MemoryError):
            answers = [cpu(p) for p in transfers]
            fallback += len(answers)
            rejections += 1
        end = tick()
        for (path, order, lease, core, opened), v in zip(active, answers, strict=True):
            if lease:
                h, begin, done = lease.result(timeout=5)
                returned.append(h)
                spans.append([core, begin - zero, done - zero])
                parkedMS.append([done - begin, max(0, done - end)])
            value = receipt(order["request"], order["token"], v)
            reply(path.with_suffix(".pipe"), order, value)
            path.unlink()
            decisions.append(
                [order["token"], order["roomTick"], order["hitBy"], *value]
            )
        marks.append([len(answers), end - before, tick() - before])

    began = os.times()
    zero = tick()
    with ThreadPoolExecutor(1) as numbers, ThreadPoolExecutor(len(cores)) as auxiliary:
        independent = None if byday else numbers.submit(submit_numeric)
        counter = 0
        try:
            while todo or workers:
                observe()
                if not byday or (
                    not workers
                    or todo
                    and workers[next(iter(workers))].job.key[:2] == todo[0].key[:2]
                ):
                    while free and todo:
                        j = todo[0]
                        if (
                            byday
                            and workers
                            and j.key[:2] != next(iter(workers.values())).job.key[:2]
                        ):
                            break
                        size = high[j.key[:2]]
                        if not claim(j.key, size):
                            view = safety.recover_capacity(
                                size, 1 + len(cores), minimum=size
                            )
                            if not view.slots or not claim(j.key, size):
                                if not workers:
                                    raise RuntimeError(
                                        "drained; stop and re-establish memory window"
                                    )
                                break
                        todo.popleft()
                        task = phys._Task(j, free.popleft(), gates, counter, "local")
                        counter += 1
                        workers[j.key] = task
                        task.start()
                if any(k.startswith("2E-") for k in workers):
                    collect(workers)
                for key, task in list(workers.items()):
                    task.drain()
                    if task.proc and task.proc.poll() is None:
                        require(
                            task.deadline is None or time.monotonic() < task.deadline,
                            "timeout",
                        )
                        continue
                    result, safe = task.finish()
                    task.close()
                    del workers[key]
                    require(
                        safe
                        and not result.error
                        and not result.exitcode
                        and not result.stdout_truncated,
                        (key, result.stderr.decode(errors="replace")[-480:]),
                    )
                    safety.release(key)
                    free.append(task.cpu)
                    span = int(result.elapsed * 1e9)
                    completion.append([key, task.cpu, tick() - zero, span])
                    if key.startswith("2E-"):
                        counters = [
                            json.loads(x)["numeric"]
                            for x in result.stdout.splitlines()
                            if "numeric" in json.loads(x)
                        ]
                        require(
                            len(counters) == 1 and counters[0]["offered"] == 4,
                            "lost response",
                        )
                        measures.append(counters[0])
                    label = key[:2]
                    if not any(q.startswith(label + "-") for q in workers) and not any(
                        q.key.startswith(label + "-") for q in todo
                    ):
                        finished.append(label)
                        if byday:
                            while checklists[label]:
                                returned.append(confirmed(checklists[label].popleft()))
                if workers:
                    time.sleep(0.0008 if workers else 0.05)
        finally:
            phys._shutdown(list(workers.values()))
        if byday:
            independent = numbers.submit(submit_numeric)
        for q in checklists.values():
            while q:
                returned.append(confirmed(q.popleft()))
        evidence = chambers.verify(None, root / "2E")
        numeric = independent.result(timeout=60)
        total = tick() - zero
    times = os.times()
    require(
        sorted(returned) == sorted(p[-1] for p in papers)
        and len(decisions) == 64
        and len(measures) == 16,
        "missing work",
    )
    require(sum(r["rolls"] for r in measures) == 20944, "different dice advancement")
    seat_ns = (
        sum(t[3] for t in completion)
        - sum(v["waitNS"] for v in measures)
        + sum(q[2] - q[1] for q in spans)
    )
    cpu_units = (
        times.children_user + times.children_system + times.user + times.system
    ) - (began.children_user + began.children_system + began.user + began.system)
    return dict(
        mode=mode,
        roundNS=total,
        cores=len(cores),
        completed=completion,
        cpuSeconds=cpu_units,
        slotIdleNS=max(0, len(cores) * total - seat_ns),
        timers=marks,
        suspensions=len(parkedMS),
        loans=parkedMS,
        fallback=fallback,
        rejections=rejections,
        branchWait=sum(v["waitNS"] for v in measures),
        worlds=evidence["parts"],
        objects=len(returned),
        scene=evidence["log"],
        confirmed=digest(sorted(returned)),
        claims=digest(sorted(decisions)),
        maxRSS=max(u[0] for u in profiles),
        peakUsed=max(u[1] for u in profiles),
        minimumFree=min(u[2] for u in profiles),
        rssReservation=high,
        firstDoneNS=min(q[2] for q in completion),
        responses=sorted([a["waitNS"] for a in measures]),
        samples=len(profiles),
        maximumC=max(temperatures, default=None),
        gateNS=cooling,
        collector=safety.reclaims,
        finalMemory=asdict(safety.poll(512 * MiB, 17)),
        numeric=numeric,
        rankEligible=False,
    )
