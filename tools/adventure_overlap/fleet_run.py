"""Run comparable batches on one node. Each action remains local to its original actor."""

from pathlib import Path
import sys, os, json, time, shutil
from time import perf_counter_ns as now
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT
from strength.node_memory import load, MiB, Budget
import chambers, fleet
from live_vault import kernel


def run(kit, work, cache, day, disk, out, rounds=3):
    sys.path.insert(0, str(kit))
    from devices import guarded, profile, device_selection, limit

    # The earlier scenario builder also owns a module called balance.
    # Device setup uses the staged implementation; restore the builder before work.
    prior = sys.modules.pop("balance", None)
    try:
        from cooperate import team, pin
    finally:
        sys.modules.pop("balance", None)
        if prior is not None:
            sys.modules["balance"] = prior
    from independent import Seeds
    from cold import input_data
    from long_queue import wire
    from packet import prepare, sha

    require(
        not disk.exists()
        and disk.resolve().is_relative_to(Path.home() / ".cache")
        and not out.exists()
        and out.resolve().is_relative_to("/tmp")
        and not out.resolve().is_relative_to(ROOT),
        "isolated study",
    )
    out.mkdir()
    disk.mkdir()
    config = load()
    hw = profile(disk, 1024, None, 300 << 30)
    from placement import cpus_by_group

    count = int(os.environ.get("DND5R_WORKERS", len(hw["physical"])))
    require(2 <= count <= min(16, len(hw["physical"])), "unsupported concurrency")
    cpus = cpus_by_group(hw["physical"], hw["groups"], count)[-1]
    require(
        hw["budgetMiB"] >= 1024
        and os.name == "posix"
        and shutil.disk_usage(out).free > 6 << 30,
        "measured environment",
    )
    limit(cpus)
    root = out / "engine"
    chambers.derive(day / "observed", root, {"court", "numeric"})
    os.environ.update(XDG_CACHE_HOME=str(disk), TMPDIR=str(out))
    allocated = Budget(config, recover=256 * MiB)
    require(allocated.claim("hardware", 1024 * MiB, 1), "no device envelope")
    with guarded(cpus) as (backend, monitor):
        build = now()
        plan, Runtime, Session, key = prepare(disk)
        verified = json.loads((kit / "controls.json").read_bytes())
        require(key == verified["kernel"], "unverified program")
        cpu = team(disk, cpus)
        try:
            fix = Seeds(cpu, disk, plan)
            frames, template, packets = input_data(key, plan, cpu, fix, verified)
        finally:
            cpu.close()
        clock = now()
        inventory = [v for _, v in Runtime().devices()]
        ix = device_selection(inventory, backend)
        require(
            ix is not None and inventory[ix] in verified["devices"],
            "different hardware",
        )
        device = inventory[ix]
        gpu = Session(device[0])
        try:
            require(gpu.properties == device, "different device")
            for _, truth, _, raw in packets:
                require(gpu.execute(raw) == truth, "invalid integers")
            result = []
            with kernel(device) as damage:
                probe = [133701, 3, 8]
                require(damage([probe]) == [fleet.cpu(probe)], "different die")
                warm = now() - clock

                def numeric():
                    pin(cpus[-1])
                    t = now()
                    rows = []
                    first = None
                    for i in range(1024):
                        seeds, truth, reference, _ = packets[i % 4]
                        raw = template.apply(frames, 8192, key, seeds, fix)
                        data = gpu.execute(raw)
                        require(
                            data == truth
                            and wire(plan.results(data, frames, 8192)) == reference,
                            "incorrect independent work",
                        )
                        rows.append(data)
                        if first is None:
                            first = now() - t
                    accepted = now() - t
                    dest = disk / "output"
                    record = b"".join(rows)
                    with dest.open("xb") as f:
                        f.write(record)
                        f.flush()
                        os.fsync(f.fileno())
                    require(record == dest.read_bytes(), "failed repack")
                    signed = sha(record)
                    dest.unlink()
                    return dict(
                        first=first,
                        accepted=accepted,
                        wall=now() - t,
                        proof=signed,
                        batches=1024,
                        requests=74752,
                    )

                reservations = {}
                for k in range(rounds):
                    modes = ["day", "world", "park"]
                    for arm in modes[k:] + modes[:k]:
                        before = now()
                        while monitor() > 64 and now() - before < 100_000_000_000:
                            time.sleep(2)
                        heat = monitor()
                        require(
                            heat < 82
                            and shutil.disk_usage(disk).free > 301 << 30
                            and shutil.disk_usage(out).free > 6 << 30,
                            "headroom",
                        )
                        tick = now()
                        dest = out / (arm + str(k))
                        dest.mkdir()
                        items, proof = fleet.jobs(
                            work, cache, dest, root, ("2A", "3A", "2E")
                        )
                        started = now()
                        entry = fleet.active_trial(
                            dest,
                            items,
                            proof,
                            cpus,
                            damage,
                            numeric,
                            monitor,
                            arm,
                            reservations,
                        )
                        entry.update(
                            round=k,
                            prepareNS=started - tick,
                            coolingNS=tick - before,
                            celsius=heat,
                            endC=monitor(),
                        )
                        require(not entry["fallback"], "failed accelerator control")
                        result.append(entry)
                        reservations = entry["rssReservation"]
                        (out / "work.json").write_bytes(
                            encode(
                                dict(
                                    rows=result,
                                    clock="ns",
                                    setup=clock - build,
                                    open=warm,
                                    kernel=key,
                                    rankEligible=False,
                                )
                            )
                        )
                        print(
                            k,
                            arm,
                            round(entry["roundNS"] / 1e9, 3),
                            entry["suspensions"],
                            entry["endC"],
                            flush=True,
                        )
                require(
                    len(
                        {
                            (
                                r["scene"],
                                r["claims"],
                                r["confirmed"],
                                r["numeric"]["proof"],
                            )
                            for r in result
                        }
                    )
                    == 1,
                    "changed work",
                )
        finally:
            gpu.close()
            fix.close()


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:7]), int(sys.argv[7]))
