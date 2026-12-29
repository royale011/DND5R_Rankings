"""A worker uses a fresh party per world and commits only a checked packet."""

from time import perf_counter_ns as now
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, sys, subprocess, os, gzip, hashlib
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from stage_opening import SUB


def key(q):
    return q["index"], q["role"], q["ruler"], q["picks"][q["hero"]]


def accepted(q, t):
    from cast_ledger import check

    check(q, t)
    require(
        not t["rankEligible"]
        and q["ruler"] in ("square", "alternating")
        and len(q["picks"]) == 4,
        "identity",
    )
    require(t["figures"] in ([0, 0], [0, 1], [0, 2], [1, 1], [1, 2], [2, 2]), "credit")
    require(
        len(t["final"]) == 4 and t["clock"] >= t["first"] and t["clock"] <= 16 * 3600,
        "timing",
    )
    starts = t["starts"]
    for i, k in enumerate(q["picks"]):
        require(
            (k.startswith("Fighter") and starts[i][2:4] == [2, 1])
            or (not k.startswith("Fighter") and starts[i][2:4] == [0, 0]),
            "spurious resources",
        )
    require(
        t["figures"][0] // 2 == int(len(t["departed"]) == 4 and not t["dead"])
        or t["figures"][0] < 2,
        "withdrawal",
    )


def run(edition, matrix, out, group, *, batch=8, earlier=None):
    require(1 <= batch <= 128, "batch bound")
    begun = now()
    out.mkdir(exist_ok=True)
    bundle = edition / (edition / "address").read_text().strip()
    source = matrix / "run.mjs"
    initial = json.loads((matrix / "all.json").read_bytes())
    require(
        digest(initial)
        == "d229fae80d627f6a30cfdc96024c6d84f74c005431cb4e1044eb06237b8ec05f",
        "changed openings",
    )
    if group == "pilot":
        jobs = [
            v
            for i, v in enumerate(initial)
            if i // 22 in {0, 1, 13, 43, 60, 286, 344, 540} and i % 22 == (i // 22) % 22
        ]
        jobs.extend([initial[i * 22 + i] for i in range(22)])
        jobs = list({key(q): q for q in jobs}.values())
    else:
        targets = {
            **{name: {name} for name in (*SUB, "Cleric", "Wizard", "Fighter", "Ref")},
            "baselines": {"Ref", "Fighter", "Cleric", "Wizard"},
            "fighter": {"Fighter", "Fighter/Champion/XPHB", "Ref"},
            "caster": {
                "Cleric",
                "Wizard",
                "Cleric/Life Domain/XPHB",
                "Wizard/Evoker/XPHB",
            },
        }
        jobs = [v for v in initial if v["role"] in targets[group]]
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 8 and out.resolve().is_relative_to("/tmp"), "isolated")

    carried = {}
    if earlier is not None:
        from pair_plan import PRIOR, RUNNER, sha
        from cast_ledger import book
        from twins import archive
        from strength.adventure.continuity_edition import opened

        # The earlier verifier rejected a legal approach when a stale
        # patient was present. In the fixed sealed program the only
        # treatment targets are patient (touch) and shoulder (arrival).
        # Every old successful charge equals the actual recipient. There
        # is no new action or changed actor in the corrected observer.
        require(
            earlier.resolve().is_relative_to("/tmp")
            and earlier.resolve() != out.resolve()
            and group == "baselines"
            and bundle.name == book()["edition"]
            and sha(source) == RUNNER
            and os.getenv("D5R_ORIGINAL", "no") == "no"
            and os.getenv("D5R_SNAPSHOT", "fixed") == "fixed",
            "no migration",
        )
        opened(bundle)
        old = archive()

    def task(n):
        chunk = jobs[n : n + batch]
        name = str(n)
        claim = digest(
            [
                chunk,
                bundle.name,
                hashlib.sha256(source.read_bytes()).hexdigest(),
                os.environ.get("D5R_ORIGINAL", "no"),
                os.environ.get("D5R_SNAPSHOT", "fixed"),
            ]
        )
        path = out / (name + ".gz")
        history = earlier / path.name if earlier is not None else None
        if path.exists() and history is not None and history.exists():
            require(
                gzip.decompress(path.read_bytes())
                == gzip.decompress(history.read_bytes()),
                "inconsistent restored result",
            )
        if path.exists() and not (history is not None and history.exists()):
            saved = json.loads(gzip.decompress(path.read_bytes()))
            require(
                saved["claim"] == claim
                and saved["proof"] == digest(saved["rows"])
                and [q for q, r in saved["rows"]] == chunk,
                "changed inputs",
            )
            for q, r in saved["rows"]:
                accepted(q, r)
            return saved["proof"], saved["ns"], True
        if earlier is not None and (earlier / path.name).exists():
            raw = gzip.decompress((earlier / path.name).read_bytes())
            saved = json.loads(raw)
            require(
                saved["claim"] == digest([chunk, bundle.name, PRIOR, "no", "fixed"])
                and saved["proof"] == digest(saved["rows"])
                and [q for q, r in saved["rows"]] == chunk,
                "unknown previous packet",
            )
            for q, r in saved["rows"]:
                accepted(q, r)
                require(
                    old[key(q)]
                    == digest({k: v for k, v in r.items() if k != "casting"}),
                    "changed observation",
                )
            carried[n] = [PRIOR, saved["claim"], saved["proof"]]
            # Preserve the previous program's actual identity on disk.
            if not path.exists():
                with path.open("xb") as handle:
                    handle.write(gzip.compress(raw, 1, mtime=0))
                    handle.flush()
                    os.fsync(handle.fileno())
            require(gzip.decompress(path.read_bytes()) == raw, "damaged transfer")
            return saved["proof"], saved["ns"], True
        f = out / (name + ".orders")
        temp = out / (name + ".answers")
        require(not temp.exists() and not f.exists(), "unclosed packet")
        f.write_bytes(encode(chunk))
        begin = now()
        proc = subprocess.run(
            ["node", "--v8-pool-size=1", str(source), str(bundle), str(f), str(temp)],
            capture_output=True,
        )
        if proc.returncode:
            print(proc.stderr.decode(errors="replace")[:1150], flush=True)
            raise ValueError(("incomplete worker", n))
        rows = json.loads(temp.read_bytes())
        require([r[0] for r in rows] == chunk, "wrong receipt")
        for q, t in rows:
            accepted(q, t)
        proof = digest(rows)
        dt = now() - begin
        raw = encode(dict(claim=claim, proof=proof, ns=dt, rows=rows))
        intermediate = path.with_suffix(".checked")
        with intermediate.open("xb") as handle:
            handle.write(gzip.compress(raw, compresslevel=1, mtime=0))
            handle.flush()
            os.fsync(handle.fileno())
        require(gzip.decompress(intermediate.read_bytes()) == raw, "persistent output")
        intermediate.rename(path)
        temp.unlink()
        f.unlink()
        return proof, dt, False

    pieces = list(range(0, len(jobs), batch))

    def lane(i):
        os.sched_setaffinity(0, {cpus[i]})
        return [(n, *task(n)) for n in pieces[i :: len(cpus)]]

    with ThreadPoolExecutor(len(cpus)) as ex:
        records = sorted(t for items in ex.map(lane, range(len(cpus))) for t in items)
    body = dict(
        group=group,
        grid="matched",
        size=len(jobs),
        batch=batch,
        source=hashlib.sha256(source.read_bytes()).hexdigest(),
        earlier=sum(r[-1] for r in records),
        recovered=sorted(carried.items()),
        program=bundle.name,
        proof=digest([r[1] for r in records]),
        time=now() - begun,
        cpuCount=len(cpus),
        rankEligible=False,
    )
    print(body, flush=True)
    (out / "done.json").write_bytes(encode(body))


if __name__ == "__main__":
    run(
        *map(Path, sys.argv[1:4]),
        sys.argv[4],
        batch=int(sys.argv[5]) if len(sys.argv) > 5 else 8,
        earlier=Path(sys.argv[6]) if len(sys.argv) > 6 else None,
    )
