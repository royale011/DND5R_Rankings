"""Run only independent 2E and numeric work together. This is a workload control."""

from pathlib import Path
import sys, os, json, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns as now
from strength.storage import ROOT
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

HERE = Path(__file__).resolve().parent


def run(kit, cache, day, disk, output):
    sys.path.insert(0, str(kit))
    from devices import guarded, profile, limit
    from cold import prepare, team, Seeds, sha

    require(
        not output.exists()
        and not disk.exists()
        and disk.resolve().is_relative_to(Path.home() / ".cache")
        and day.resolve().is_relative_to("/tmp")
        and not day.resolve().is_relative_to(ROOT),
        "work areas",
    )
    require(
        os.name == "posix" and shutil.disk_usage("/tmp").free > 10 << 30,
        "physical benchmark environment",
    )
    env = profile(disk.parent, 512, None, 300 << 30)
    cores = env["physical"][:16]
    require(len(cores) == 16 and env["budgetMiB"] >= 512, "changed hardware allowance")
    limit(cores)
    records = []
    with guarded(cores) as (backend, monitor):
        disk.mkdir()
        os.environ.update(TMPDIR=str(disk), TEMP=str(disk), TMP=str(disk))
        started = now()
        plan, _, _, kernel = prepare(disk)
        cpu = team(disk, cores)
        try:
            fix = Seeds(cpu, disk, plan)
            fix.close()
        finally:
            cpu.close()
        binary = {
            p.name: sha(p.read_bytes()) for p in disk.iterdir() if p.suffix == ".so"
        }
        require(len(binary) == 2, "build")
        (disk / "build.json").write_bytes(
            encode(dict(kernel=kernel, cpus=cores, binary=binary))
        )
        startup = now() - started

        def task(cmd, env):
            begin = now()
            with subprocess.Popen(
                cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
            ) as p:
                try:
                    while True:
                        try:
                            stdout, stderr = p.communicate(timeout=0.7)
                            break
                        except subprocess.TimeoutExpired:
                            monitor()
                            require(now() - begin < 120_000_000_000, "timeout")
                except BaseException:
                    p.terminate()
                    p.communicate()
                    raise
                require(not p.returncode, stderr.decode(errors="replace")[-640:])
                return now() - begin, stdout

        def repeat(index, mode):
            rest = now()
            while monitor() > 76 and now() - rest < 45_000_000_000:
                time.sleep(1)
            temperature = monitor()
            require(temperature < 82, "too warm to start")
            rest = now() - rest
            require(shutil.disk_usage(disk).free > 301 << 30, "reserve")
            name = f"overlap-{index}-{mode}"
            out = day / name
            home = disk / name
            home.mkdir()
            env = dict(os.environ, TMPDIR=str(day), XDG_CACHE_HOME=str(home))

            # Forcing a separate cache only for the accelerator comparison
            # does not move CPU results to the test device.
            def numeric():
                variant = "cpu" if mode == "cpu" else "only"
                tm, raw = task(
                    [
                        sys.executable,
                        "-IB",
                        str(kit / "cold.py"),
                        "one",
                        str(disk),
                        variant,
                        "1024",
                        backend,
                        ",".join(map(str, cores)),
                    ],
                    env,
                )
                rec = json.loads(raw)
                require(
                    not rec["fault"]
                    and rec["cpu"] + rec["gpu"] == 1024
                    and rec["retried"] == 0,
                    "unqualified numeric arm",
                )
                return tm, rec

            def vault():
                t, _ = task(
                    [
                        sys.executable,
                        "-B",
                        str(HERE / "chambers.py"),
                        str(cache),
                        str(day / "observed"),
                        str(day / "ref"),
                        str(out),
                        "court",
                        "fast",
                        "7",
                    ],
                    env,
                )
                result = json.loads((out / "measured.json").read_bytes())
                return t, result

            t = now()
            with ThreadPoolExecutor(2) as executor:
                work = executor.submit(vault)
                if mode == "overlap":
                    extra = executor.submit(numeric)
                vault_ns, r = work.result()
                elapsed, receipt = extra.result() if mode == "overlap" else numeric()
            stop = now()
            trial = dict(
                round=index,
                mode=mode,
                temperature=temperature,
                cooling=rest,
                after=monitor(),
                wall=stop - t,
                vault=vault_ns,
                events=r["report"]["proof"],
                log=r["receipts"]["log"],
                count=r["report"]["count"],
                numeric=elapsed,
                dice=receipt["proof"],
                first=receipt["first"],
                qualified=receipt["qualified"],
                gpu=receipt["gpu"],
            )
            records.append(trial)
            print(
                mode, index, round(trial["wall"] / 1e9, 2), trial["after"], flush=True
            )

        modes = ["cpu", "serial", "overlap"]
        for i in range(3):
            for arm in modes[i:] + modes[:i]:
                repeat(i, arm)
        require(
            len({(r["events"], r["log"], r["dice"]) for r in records}) == 1,
            "unequal outputs",
        )
        output.write_bytes(
            encode(
                dict(
                    build=startup,
                    clock="ns",
                    kernel=kernel,
                    measurements=records,
                    rankEligible=False,
                )
            )
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:6]))
