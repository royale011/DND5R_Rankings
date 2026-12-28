"""Keep each signed program isolated across prefix extensions on Linux."""

import json
import os
import select
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Empty, SimpleQueue
from types import SimpleNamespace

from milestones import replace

from strength.adventure.chain_catalog import require
from strength.physical_workers import physical_cpus

HERE = Path(__file__).parent


def resident(file):
    text = replace(
        file.read_text(),
        "process.stdout.write(JSON.stringify(supplied.jobs.map(evaluate)));",
        (HERE / "resident.inc").read_text(),
    )
    dest = file.with_name("resume.mjs")
    dest.write_text(text)
    return dest


class Pool:
    def __init__(self, count, dynamic=False):
        self.dynamic = dynamic
        cores = physical_cpus()
        require(
            sys.platform == "linux"
            and 1 <= count <= len(cores)
            and shutil.which("taskset"),
            "Linux physical workers only",
        )
        self.cores = cores[:count]
        self.live = {}
        self.lanes = {}
        self.pool = ThreadPoolExecutor(max_workers=count)

    def start(self, job, lane):
        argv = ["taskset", "-c", str(lane), *job.argv]
        p = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={
                **os.environ,
                "UV_THREADPOOL_SIZE": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
            },
        )
        self.live[job.key] = p
        return p

    def advance(self, tasks, prior, n, masks=None):
        pending = SimpleQueue()
        groups = {k: [] for k in self.cores}
        for i, job in enumerate(tasks):
            if not prior and self.dynamic:
                pending.put(job)
                continue
            if prior == 0:
                require(job.key not in self.lanes, "duplicate level")
                self.lanes[job.key] = self.cores[i % len(self.cores)]
            else:
                require(job.key in self.live, "unstarted branch")
            groups[self.lanes[job.key]].append(job)

        def one(pair):
            lane, work = pair
            completed = []
            while True:
                if self.dynamic and not prior:
                    try:
                        job = pending.get_nowait()
                    except Empty:
                        break
                    self.lanes[job.key] = lane
                elif work:
                    job = work.pop(0)
                else:
                    break
                p = self.live[job.key] if prior else self.start(job, lane)
                p.stdin.write(
                    json.dumps(
                        {
                            "start": prior,
                            "end": n,
                            "selected": masks[job.key] if masks is not None else None,
                        }
                    ).encode()
                    + b"\n"
                )
                p.stdin.flush()
                if not select.select([p.stdout, p.stderr], [], [], 600)[0]:
                    raise TimeoutError(job.key)
                ready = select.select([p.stdout, p.stderr], [], [], 0)[0]
                if p.stderr in ready:
                    raise RuntimeError(
                        (job.key, p.stderr.readline().decode(errors="replace")[:420])
                    )
                data = p.stdout.readline(262144)
                require(data.endswith(b"\n"), "incomplete result")
                completed.append(
                    SimpleNamespace(
                        key=job.key,
                        stdout=data,
                        error=None,
                        exitcode=0,
                        timed_out=False,
                        stdout_truncated=False,
                    )
                )
            return completed

        return [r for chunk in self.pool.map(one, groups.items()) for r in chunk]

    def close(self):
        self.pool.shutdown()
        invalid = []
        for p in self.live.values():
            if p.stdin and not p.stdin.closed:
                p.stdin.close()
        for key, p in self.live.items():
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                invalid.append(key)
            if p.returncode:
                invalid.append(key)
            p.stdout.close()
            p.stderr.close()
        require(not invalid, ("worker exit", invalid))
