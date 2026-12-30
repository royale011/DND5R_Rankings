"""Calibrate with signed real observations. Replay control workloads, never score them."""

from __future__ import annotations
import gc, gzip, hashlib, json, shutil, sys, time
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent
if __package__:
    from .receipt_plan import Price, Plan, METHODS, charge
else:
    sys.path.insert(0, str(ROOT))
    from receipt_plan import Price, Plan, METHODS, charge

ns = time.perf_counter_ns
MiB = 1 << 20


def require(ok):
    if not ok:
        raise ValueError("do not retain results from this trial")


def encode(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":")).encode()


def digest(b):
    return hashlib.sha256(b).digest()


def events(ids, inspect=False):
    """Only present dependencies are disclosed. Three consumers of a
    coalesced comparison share the same group. No result or future order is
    delivered to the eviction policy. Version fences are negative controls."""
    for j in ids:
        yield ("new", j, 0, 0)
        if inspect and j % 5 != 1:
            yield ("new", j, 0, 1)
        if inspect and j % 3 == 1:
            yield ("new", j, 0, 2)
    for j in ids:
        yield ("use", j, 0, 0)
    if not inspect:
        return
    # Decided only when the primary scan has closed.
    for j in ids:
        if j % 3 == 1 and j % 7 == 1:
            yield ("cancel", j, 0, 2)
        if j % 11 == 0:
            if j % 5 != 1:
                yield ("cancel", j, 0, 1)
            if j % 3 == 1 and j % 7 != 1:
                yield ("cancel", j, 0, 2)
            yield ("retire", j, 0, None)
            yield ("new", j, 1, 3)
    for j in reversed(ids):
        if j % 11 == 0:
            yield ("use", j, 1, 3)
        elif j % 5 != 1:
            yield ("use", j, 0, 1)
    for j in ids:
        if j % 11 and j % 3 == 1 and j % 7 != 1:
            yield ("use", j, 0, 2)


def calibrate(root, index, monitor):
    start = ns()
    prices = {}
    samples = []
    extra = 0
    for j, (_, proof) in index.items():
        if j % 64 == 0:
            monitor()
        f = root / f"{j}.gz"
        raw = gzip.decompress(f.read_bytes())
        require(digest(raw) == proof)
        # Only a subset has a pre-existing, validated decoded copy.
        if j % 2:
            copy = root / f"{j}.bin"
            with copy.open("xb") as w:
                extra += w.write(raw)
        costs = []
        for _ in range(3):
            t = ns()
            packed = f.read_bytes()
            a = ns()
            value = gzip.decompress(packed)
            b = ns()
            require(digest(value) == proof)
            c = ns()
            expanded = 0
            if j % 2:
                cached = copy.read_bytes()
                expanded = ns() - c
                require(digest(cached) == proof)
            costs.append((a - t, b - a, expanded, c - b))
        read, decode, expanded, verify = map(median, zip(*costs, strict=True))
        prices[j] = Price(charge(proof * 3, len(raw)), read + decode, expanded, verify)
        samples.append(
            [j, len(raw), len(packed), read, decode, expanded, verify, ns() - start]
        )
    return samples, prices, extra, ns() - start


def order(index):
    return digest(encode([[i, k.hex(), d.hex()] for i, (k, d) in index.items()]))


def replay(
    root,
    index,
    prices,
    stream,
    method,
    budget,
    *,
    tier=False,
    actual=False,
    maintenance=0,
):
    scope = order({j: index[j] for j in sorted({e[1] for e in stream})})
    # Version 1 requires a new independent validation, even for an unchanged payload.
    keys = {
        (j, r): scope + digest(encode([j, r]) + k) + h
        for j, (k, h) in index.items()
        for r in (0, 1)
    }
    proof = hashlib.sha256()
    cache = Plan(method, budget)
    hits = benefit = restore = verify = first = reads = decodes = expanded = 0
    bitset = bytearray()
    count = 0
    policy = 0
    cpu = time.process_time_ns()
    t = ns()
    for op, j, rev, slot in stream:
        a = ns()
        token = keys[j, rev]
        group = j, rev, slot
        if op == "new":
            cache.announce(group, token)
        elif op == "cancel":
            cache.cancel(group)
        elif op == "retire":
            cache.invalidate(token)
        elif op == "use":
            got, data = cache.take(group)
            require(got == token)
            policy += ns() - a
            count += 1
            price = prices[j]
            raw = price.expanded if tier else 0
            bill = Price(price.size, price.compressed, raw, price.verify, maintenance)
            hit = data is not None
            bitset.append(int(hit))
            if hit:
                hits += 1
                benefit += bill.retrieve
            else:
                a = ns()
                decoded = raw and raw < price.compressed
                expanded += int(bool(decoded))
                if actual:
                    path = root / (f"{j}.bin" if decoded else f"{j}.gz")
                    buf = path.read_bytes()
                    mid = ns()
                    reads += mid - a
                    data = buf if decoded else gzip.decompress(buf)
                    decodes += ns() - mid
                    del buf
                else:
                    data = True
                restore += ns() - a
            expected = index[j][1]
            a = ns()
            signed = digest(data) if actual else expected
            require(signed == expected)
            verify += ns() - a
            proof.update(token + signed)
            a = ns()
            cache.settle(token, data, bill)
            del data
            if not first:
                first = ns() - t
        else:
            raise ValueError(op)
        policy += ns() - a
    require(not cache.pending and not sum(cache.refs.values()) and cache.peak <= budget)
    # Discardable memory is released before the final clock.
    peak = cache.peak
    del cache
    return dict(
        hits=hits,
        requests=count,
        held=peak,
        first=first,
        wall=ns() - t,
        cpu=time.process_time_ns() - cpu,
        policy=policy,
        restored=restore,
        read=reads,
        decode=decodes,
        verify=verify,
        expanded=expanded,
        predicted=benefit,
        proof=proof.hexdigest(),
        hitMask=sum(x << i for i, x in enumerate(bitset))
        .to_bytes((count + 7) // 8, "little")
        .hex(),
    )


def series(work, report, monitor, guard, cores):
    ledger = json.loads((work / "ledger.json").read_bytes())
    index = {j: (bytes.fromhex(k), bytes.fromhex(h)) for j, k, h in ledger}
    require(len(index) in (296, 680) and len(index) == len(ledger))
    log, prices, bytes_, setup = calibrate(work, index, monitor)
    # Use only a past control run on 3A for the cost of bookkeeping.
    training = list(events(list(range(384, 576)), True))
    small = replay(None, index, prices, training, "net", 4 * MiB)
    upkeep = small["policy"] // small["requests"]
    results = []
    bykey = {}
    for name in ("3A", "2E"):
        ids = list(range(384, 576)) if name == "3A" else list(range(576, 680))
        for mode in ("scan", "packed", "tier"):
            stream = list(events(ids, mode != "scan"))
            bykey[name, mode] = stream
    for rep in range(3):
        for (name, mode), stream in bykey.items():
            # Fixed before examining the held-out 2E. Same charge and ledger for all arms.
            cases = [("none", 0)] + [
                (p, k)
                for k in ([32] if mode == "scan" else [2, 8, 32])
                for p in METHODS[1:]
            ]
            if rep == 1:
                cases.reverse()
            if rep == 2:
                mid = len(cases) // 2
                cases = cases[mid:] + cases[:mid]
            temp = monitor()
            for p, k in cases:
                require(guard.poll(1, 2).allowance > 0)
                gc.collect()
                row = replay(
                    work,
                    index,
                    prices,
                    stream,
                    p,
                    k * MiB,
                    tier=mode == "tier",
                    actual=True,
                    maintenance=upkeep,
                )
                results.append(
                    dict(task=name, path=mode, run=rep, cache=p, budget=k, **row)
                )
            heat = monitor()
            report["thermal"].append([name, mode, rep, temp, heat])
    report.update(
        records=results,
        logs=log,
        ledger=ledger,
        setup=setup,
        extra=bytes_,
        scope=order(index).hex(),
        upkeep=upkeep,
        rankEligible=False,
        code={
            n: digest((ROOT / n).read_bytes()).hex()
            for n in ("receipt_plan.py", "price_test.py")
        },
    )
    for name, mode in bykey:
        rows = [r for r in results if r["task"] == name and r["path"] == mode]
        require(len({r["proof"] for r in rows}) == 1)
        if mode == "scan":
            require(not sum(r["hits"] for r in rows))


def main(out):
    from devices import guarded, limit, phys
    from node_memory import Budget, load

    cpus = phys.physical_cpus()
    limit(cpus)
    guard = Budget(load(), recover=128 * MiB)
    require(
        shutil.disk_usage(ROOT).free
        > (301 if sys.platform == "linux" else 10) * (1 << 30)
        and guard.claim("scan", 128 * MiB, 1)
    )
    result = dict(
        platform=sys.platform,
        devices=[],
        cores=len(cpus),
        thermal=[],
        python=list(sys.version_info[:3]),
    )
    with guarded(cpus) as (_, monitor):
        limit(cpus[:1])
        series(ROOT, result, monitor, guard, cpus)
    out.write_bytes(encode(result))


if __name__ == "__main__":
    require(sys.argv[2:] == ["--run"])
    main(Path(sys.argv[1]).resolve())
