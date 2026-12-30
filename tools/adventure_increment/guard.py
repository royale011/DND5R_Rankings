"""Supervise only this isolated local computation. Never change the power profile."""

import os, sys, time, signal, subprocess, shutil, json
from pathlib import Path
from contextlib import ExitStack
from time import perf_counter_ns as now
from strength.node_memory import Budget, load, MiB
from strength.physical_workers import physical_cpus


def fenced_process(command, stream):
    """The monitor owns the only write end of a pipe. A separate process
    watches for EOF to close this job even while the worker group is paused.
    No process from outside this invocation can become a target."""
    from contextlib import contextmanager

    @contextmanager
    def start():
        r, w = os.pipe()
        # The child is the group leader. Keep an additional small guardian
        # outside that group. It has no timer that could restart computation.
        with ExitStack() as cleanup:
            cleanup.callback(os.close, r)
            cleanup.callback(os.close, w)
            p = subprocess.Popen(
                command, start_new_session=True, stdout=stream, stderr=subprocess.STDOUT
            )
            try:
                conn = os.pidfd_open(p.pid)
                cleanup.callback(os.close, conn)
                guard = subprocess.Popen(
                    [
                        sys.executable,
                        "-IB",
                        "-c",
                        """import os,select,signal,sys
r,pid,conn=map(int,sys.argv[1:])
if not os.read(r,1) and not select.select([conn],[],[],0)[0]:
    try:
        if os.getpgid(pid)==pid:
            os.killpg(pid,signal.SIGKILL)
    except ProcessLookupError:pass
""",
                        str(r),
                        str(p.pid),
                        str(conn),
                    ],
                    start_new_session=True,
                    pass_fds=(r, conn),
                    stdin=subprocess.DEVNULL,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                )
                try:
                    yield p, guard
                finally:
                    if p.poll() is None and os.getpgid(p.pid) == p.pid:
                        os.killpg(p.pid, signal.SIGKILL)
                        p.wait(timeout=5)
                    if guard.poll() is None:
                        os.write(w, b"x")
                    guard.wait(timeout=5)
            finally:
                if p.poll() is None and os.getpgid(p.pid) == p.pid:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait(timeout=5)

    return start()


def run(kit, out, cmd):
    sys.path.insert(0, str(kit))
    from devices import guarded

    cpus = physical_cpus()
    if not cpus or out.exists() or not out.resolve().is_relative_to(Path("/tmp")):
        raise ValueError("scope")
    account = Budget(load(), recover=384 * MiB)
    if not account.claim("program", max(3, len(cpus) + 1) * 1024 * MiB, 1):
        raise ValueError("memory")

    def disk():
        return (
            shutil.disk_usage(Path.home()).free > 301 << 30
            and shutil.disk_usage("/tmp").free > 6 << 30
        )

    if not disk():
        raise ValueError("reserve")
    t = now()
    with ExitStack() as stack:
        while True:
            try:
                _, watch = stack.enter_context(guarded(cpus))
                break
            except BlockingIOError:
                if now() - t >= 1_200_000_000_000:
                    raise
                time.sleep(3)
            except ValueError as exc:
                if str(exc) != "busy" or now() - t >= 1_200_000_000_000:
                    raise
                time.sleep(2)
        claimed = now()
        while watch() > 65 and now() - claimed < 95_000_000_000:
            time.sleep(1)
        if watch() > 72:
            raise RuntimeError("warm host")
        # The two-lane recovery hit the device guard during a short
        # temperature spike. Pause earlier without relaxing its hard cutoff.
        pause_at = 82 if len(cpus) > 1 else 87
        trace = []
        start = now()
        pauses = []
        held = False
        with (
            out.with_suffix(".log").open("xb") as stream,
            fenced_process(cmd, stream) as (p, lease),
        ):

            def send(action):
                if p.poll() is None and os.getpgid(p.pid) == p.pid:
                    os.killpg(p.pid, action)

            try:
                while p.poll() is None:
                    if lease.poll() is not None:
                        raise RuntimeError("lost process lease")
                    c = watch()
                    snapshot = account.poll(1, 2)
                    if (
                        not snapshot.allowance
                        or snapshot.free < snapshot.reserved
                        or not disk()
                    ):
                        raise RuntimeError("insufficient room")
                    if c >= pause_at and not held:
                        send(signal.SIGSTOP)
                        held = True
                        pauses.append([now() - start])
                    if held and c <= 71:
                        send(signal.SIGCONT)
                        held = False
                        pauses[-1].append(now() - start)
                    if held and now() - start - pauses[-1][0] > 100_000_000_000:
                        raise RuntimeError("no thermal recovery")
                    trace.append((now() - start, c))
                    if len(trace) % 50 == 0:
                        out.with_suffix(".live").write_text(
                            json.dumps([len(trace), trace[-1], len(pauses)])
                        )
                    time.sleep(0.1)
            except BaseException:
                # Never mark a failed attempt complete. Keep a separate receipt
                # for its elapsed observation window, even while the host is hot.
                elapsed = now() - start
                interrupted = [list(v) for v in pauses]
                if interrupted and len(interrupted[-1]) == 1:
                    interrupted[-1].append(elapsed)
                out.with_suffix(".interrupted").write_text(
                    json.dumps(
                        dict(
                            count=len(cpus),
                            origin=start,
                            wait=start - t,
                            wall=elapsed,
                            intervals=interrupted,
                            peak=max((v for _, v in trace), default=None),
                            status="interrupted",
                            pauseAt=pause_at,
                            rankEligible=False,
                        )
                    )
                )
                raise
            finally:
                if held:
                    send(signal.SIGCONT)
                if p.poll() is None:
                    send(signal.SIGINT)
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        send(signal.SIGTERM)
                        p.wait(timeout=10)
            end = now()
        report = dict(
            count=len(cpus),
            origin=start,
            wait=start - t,
            wall=end - start,
            intervals=pauses,
            peak=max(v for _, v in trace),
            status=p.returncode,
            pauseAt=pause_at,
        )
        out.write_text(json.dumps(report))
        print(
            report["count"],
            report["wall"] / 1e9,
            len(pauses),
            report["peak"],
            flush=True,
        )
        if p.returncode:
            print(out.with_suffix(".log").read_text()[-750:], file=sys.stderr)
            raise SystemExit(p.returncode)


if __name__ == "__main__":

    def shutdown(signum, _frame):
        # Let the process-group cleanup run also on an interrupted console.
        signal.signal(signum, signal.SIG_IGN)
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGHUP, shutdown)
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
