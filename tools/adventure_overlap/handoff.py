"""One finite queue of independent actions. Device start, work and cleanup are separate."""

from __future__ import annotations
import math
import threading
import time
from collections import deque
from statistics import median


def worth_start(
    count, cpu_ns, device_ns, start_ns, *, queue_ns=0, cleanup_ns=0, margin=0.10
):
    # Allow the CPU to drain the queue during startup. A solo device
    # estimate is intentionally conservative when both can keep working.
    values = (cpu_ns, device_ns, start_ns, queue_ns, cleanup_ns)
    if (
        type(count) is not int
        or count <= 0
        or not 0 <= margin < 1
        or any(
            type(t) not in (int, float) or not math.isfinite(t) or t < 0 for t in values
        )
        or min(cpu_ns, device_ns) <= 0
    ):
        return False
    done = math.floor((queue_ns + start_ns) / cpu_ns)
    remain = count - done
    return (
        remain > 0
        and start_ns + queue_ns + cleanup_ns + remain * device_ns
        < count * cpu_ns * (1 - margin)
    )


class InvalidResult(RuntimeError):
    pass


def run(
    count,
    execute_cpu,
    boot,
    execute_device,
    verify,
    *,
    warm_ns,
    mode="overlap",
    on_start=None,
    monitor=None,
):
    """Return all results in caller order or fail. Boot returns a checked worker.

    The caller owns qualification, authorization and fallback resources.
    A context is never used before its self-test returns. A failed device
    disables that path for the rest of the queue, including all its outputs.
    """
    if (
        mode not in ("cpu", "overlap", "serial", "only", "handover")
        or type(count) is not int
        or count < 1
    ):
        raise ValueError("invalid work list")
    if type(warm_ns) not in (int, float) or not math.isfinite(warm_ns) or warm_ns <= 0:
        raise ValueError("no positive estimate")
    lock = threading.Lock()
    released = threading.Event()
    ready = threading.Event()
    stop = threading.Event()
    pending = deque(range(count))
    answers = [None] * count
    owners = [None] * count
    stats = dict(
        mode=mode,
        count=count,
        cpuBefore=0,
        remaining=None,
        first=None,
        last=0,
        qualified=None,
        closed=None,
        total=0,
        readyStart=None,
        fault=None,
        skipped=None,
        attempted=0,
        retried=0,
        discarded=0,
    )
    observations = {"cpu": [], "gpu": []}
    finish = {"cpu": 0, "gpu": 0}
    now = time.perf_counter_ns
    start = now()

    def admit(i, lane, value, t):
        if value is None or verify(i, value) is not True:
            raise InvalidResult("verification failed")
        with lock:
            if answers[i] is not None:
                raise RuntimeError("duplicate claim")
            done = now() - start
            observations[lane].append((done, done - t))
            answers[i] = value
            owners[i] = lane
            if stats["first"] is None:
                stats["first"] = done
            stats["last"] = done
            finish[lane] = 0
            if lane == "cpu":
                stats["cpuLast"] = done

    def take(lane):
        with lock:
            if stop.is_set() or not pending:
                return None
            if (
                mode == "handover"
                and lane == "cpu"
                and ready.is_set()
                and not stats["skipped"]
                and not stats["fault"]
            ):
                return None
            t = now() - start
            # Decline a last claim when the other lane can finish sooner.
            if (
                ready.is_set()
                and not stats["fault"]
                and mode not in ("only", "handover")
            ):
                other = "gpu" if lane == "cpu" else "cpu"

                def cost(k):
                    values = observations[k]
                    return median(v[1] for v in values[-12:]) if values else warm_ns

                mine = cost(lane)
                theirs = cost(other)
                if (
                    mine > max(0, finish[other] - t) + len(pending) * theirs
                    and finish[other] > t
                ):
                    return None
                finish[lane] = t + mine
            return pending.popleft(), t

    def accelerator():
        obj = None
        try:
            released.wait()
            if on_start:
                on_start()
            stats["readyStart"] = now() - start
            obj = boot()
            with lock:
                stats["qualified"] = now() - start
                stats["remaining"] = len(pending)
                stats["cpuBefore"] = len(observations["cpu"])
                # GPU setup is sunk at this point. Decide from remaining
                # independent work and observed service cost, never scores.
                times = observations["cpu"]
                if not pending:
                    stats["skipped"] = "drained"
                elif (
                    mode in ("overlap", "handover")
                    and times
                    and len(pending) * median(v[1] for v in times[-12:]) <= warm_ns
                ):
                    stats["skipped"] = "tail"
                ready.set()
            if stats["skipped"]:
                return
            while (job := take("gpu")) is not None:
                i, t = job
                stats["attempted"] += 1
                admit(i, "gpu", execute_device(obj, i), t)
        except Exception as e:
            stats["fault"] = type(e).__name__
        finally:
            ready.set()
            if obj is not None:
                try:
                    obj.close()
                except Exception as e:
                    stats["fault"] = type(e).__name__
            stats["closed"] = now() - start

    worker = threading.Thread(target=accelerator) if mode != "cpu" else None
    if worker:
        worker.start()
    released.set()
    try:
        if mode in ("serial", "only"):
            ready.wait()
        # A failed dedicated GPU run must take the same replay path whether
        # the device fails before or after this thread sees its ready flag.
        if mode != "only":
            while (job := take("cpu")) is not None:
                i, t = job
                if monitor and i % 128 == 0:
                    monitor()
                admit(
                    i,
                    "cpu",
                    execute_cpu(
                        i,
                        ready.is_set()
                        and stats["qualified"] is not None
                        and not stats["fault"]
                        and not stats["skipped"],
                    ),
                    t,
                )
    except BaseException:
        stop.set()
        raise
    finally:
        if worker:
            worker.join()
    if stats["fault"]:
        # Work from a rejected device never starts the trusted-result clock.
        stats["first"] = observations["cpu"][0][0] if observations["cpu"] else None
    for i in range(count):
        if stats["fault"] and owners[i] == "gpu":
            answers[i] = owners[i] = None
            stats["discarded"] += 1
        if answers[i] is None:
            if monitor and i % 128 == 0:
                monitor()
            stats["retried"] += 1
            t = now() - start
            admit(i, "cpu", execute_cpu(i, False), t)
    if not all(owners):
        raise RuntimeError("incomplete request")
    stats["cpu"] = owners.count("cpu")
    stats["gpu"] = owners.count("gpu")
    stats["total"] = now() - start
    for lane, samples in observations.items():
        stats[lane + "Work"] = sum(row[1] for row in samples)
        stats[lane + "Median"] = (
            int(median(row[1] for row in samples)) if samples else None
        )
    return answers, stats
