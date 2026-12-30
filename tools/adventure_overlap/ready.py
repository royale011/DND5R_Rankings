"""Reuse reviewed 2E inputs only. No timing-dependent decisions in the game."""

from time import perf_counter_ns as ns

START = ns()
import sys, hashlib, gzip, json, shutil
from pathlib import Path
from strength.physical_workers import Job, physical_cpus
from strength.adventure.verified_bytes import read_edition
from strength.adventure.validation import digest, encode

if __package__:
    from .permit import execute, MiB
else:
    from permit import execute, MiB

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = "8239d3a7d8a4bd910b0a188b07b189d9c71bf3bce219d9c9ad5b86c1adef3299"


def check(flag, why):
    if not flag:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fresh(folder):
    check(
        not folder.exists()
        and folder.resolve().is_relative_to("/tmp")
        and not folder.resolve().is_relative_to(ROOT.resolve())
        and shutil.disk_usage(Path.home()).free > 301 << 30,
        "scratch",
    )
    folder.mkdir()


def enroll(cache, day, out):
    # Prepare once, separately from worker execution.
    import chambers, cases

    fresh(out)
    root = out / "src"
    chambers.derive(day / "observed", root, {"court"})
    material = out / "requests"
    material.mkdir()
    inputs, _ = cases.library.validate(cache, "2E", cases.branch.CACHE)
    ids = [i for i, t in enumerate(inputs) if t["day"] == "2E"]
    original, _ = cases.build_jobs(cache, root, material, ids, "fast")
    commands = chambers.groups(original, 7)
    check(len(commands) == 16 and len(ids) == 52, "grouping changed")
    program = {}
    batches = []
    for j in commands:
        file = Path(j.argv[2])
        folder = Path(j.argv[3])
        check(
            file == root / "2E.mjs" and folder.parent == root / "programs",
            "different script",
        )
        code = read_edition(folder)
        program[folder.name] = json.loads(code["doomvault.json"])["native"]
        rows = json.loads(j.argv[-1])
        for r in rows:
            r["folder"] = int(Path(r["folder"]).name)
        batches.append([folder.name, rows])
    signed = dict(
        script=sha(root / "2E.mjs"), program=program, batches=batches, ids=ids
    )
    (out / "plan.json").write_bytes(encode(signed))
    print(sha(out / "plan.json"), (ns() - START) / 1e9)


def materialize(root, stamp):
    file = root / "plan.json"
    packet = file.read_bytes()
    check(hashlib.sha256(packet).hexdigest() == stamp, "changed workload")
    doc = json.loads(packet)
    folder = root / "src"
    check(sha(folder / "2E.mjs") == doc["script"], "changed controller")
    for key, value in doc["program"].items():
        for tag in (key, value):
            path = folder / "programs" / tag
            check(path.parent == folder / "programs" and len(tag) == 64, "bad unit")
            read_edition(path)
    return doc


def repeat(root, plan, out):
    t = ns()
    fresh(out)
    cases = []
    for n in plan["ids"]:
        check(type(n) is int and n >= 0, "bad input position")
        (out / str(n)).mkdir()
    folder = root / "src"
    for i, (key, group) in enumerate(plan["batches"]):
        check(key in plan["program"], "unknown program")
        job = encode([dict(r, folder=str(out / str(r["folder"]))) for r in group])
        cases.append(
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(folder / "2E.mjs"),
                    str(folder / "programs" / key),
                    job.decode(),
                ],
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                    "VERIFY_TERRAIN": "no",
                },
                timeout=320,
            )
        )
    return cases, ns() - t


def verify(folder):
    rows = []
    for f in sorted(folder.glob("*/*.gz")):
        raw = gzip.decompress(f.read_bytes())
        rows.append([f.relative_to(folder).as_posix(), hashlib.sha256(raw).hexdigest()])
    check(len(rows) == 104 and digest(rows) == EXPECTED, "reject this entire trial")
    return EXPECTED


def shorten_tail(batches, count):
    """Merge one pair under exactly the same observed opening. Never cross editions."""
    if __package__:
        from .regroup import LATE
    else:
        from regroup import LATE

    if count != len(batches) - 1:
        return batches
    eligible = {}
    pairs = []
    for i, (program, group) in enumerate(batches):
        keys = {
            encode(
                [
                    program,
                    r["modes"],
                    {k: v for k, v in r["q"].items() if k not in LATE},
                ]
            )
            for r in group
            if r["resume"] is True and len(r["modes"]) == 1 and LATE <= r["q"].keys()
        }
        check(
            len(keys) == 1
            and all(
                r["resume"] is True and len(r["modes"]) == 1 and LATE <= r["q"].keys()
                for r in group
            ),
            "ineligible prefix",
        )
        k = keys.pop()
        if k in eligible:
            j = eligible[k]
            length = len(group) + len(batches[j][1])
            if length <= 14:
                pairs.append((length, j, i))
        else:
            eligible[k] = i
    if not pairs:
        return batches
    _, a, b = min(pairs)
    combo = [batches[a][0], batches[a][1] + batches[b][1]]
    return [combo] + [item for i, item in enumerate(batches) if i not in (a, b)]


def run(root, stamp, out, workers, joined=False):
    check(0 < workers <= len(physical_cpus()), "worker count")
    plan = materialize(root, stamp)
    if joined:
        plan["batches"] = shorten_tail(plan["batches"], workers)
    jobs, prep = repeat(root, plan, out)
    before = ns()
    values = execute(jobs, workers, unit=512 * MiB, minimum=384 * MiB)
    after = ns()
    check(
        len(values) == len(plan["batches"])
        and all(
            not t.error
            and not t.exitcode
            and not t.timed_out
            and not t.stdout_truncated
            for t in values
        ),
        "worker failed",
    )
    proof = verify(out)
    times = [x.elapsed for x in values]
    row = dict(
        startupNS=before - START - prep,
        prepareNS=prep,
        workerNS=after - before,
        verifyNS=ns() - after,
        proof=proof,
        workers=workers,
        groups=len(jobs),
        workS=sum(times),
        tailS=max(times) - sum(times) / len(times),
        rankEligible=False,
    )
    (out / "timing.json").write_bytes(encode(row))
    print(row)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        enroll(*map(Path, sys.argv[2:5]))
    else:
        run(
            Path(sys.argv[1]),
            sys.argv[2],
            Path(sys.argv[3]),
            int(sys.argv[4]),
            sys.argv[5:] == ["join"],
        )
