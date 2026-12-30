"""Export a fresh local-only comparison from the archived DPR observations."""

from pathlib import Path
import json, gzip, sys, csv, shutil, hashlib
from strength.storage import ROOT, checksum
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
LOCAL = ROOT / "docs/work-notes/published-coverage/local_dice"
sys.path.insert(0, str(LOCAL.parent))
from local_dice.adapter import allowed
from local_dice.qualify import JS, serial
import official_damage_barbs_kernel as official
import official_damage_barbs_extension as expanded
import extension_damage_kernel as ext


def stage(archive, receipts, out, work):
    require(
        not out.exists()
        and not work.exists()
        and all(
            p.resolve().is_relative_to("/tmp") and not p.resolve().is_relative_to(ROOT)
            for p in (work, out)
        ),
        "scratch only",
    )
    work.mkdir()
    out.mkdir()
    q = json.loads((receipts / "qualification.json").read_bytes())
    require(q["complete"] is True, "missing previous study")
    for filename, h in q["source_sha256"].items():
        require(
            Path(filename).name == filename and checksum(receipts / filename) == h,
            "damaged original",
        )
        if filename != "fixtures.json.gz":
            require(checksum(LOCAL / filename) == h, "different kernel")
    tickets = json.load(gzip.open(archive, "rb"))
    with (receipts / "remote-ticket-comparison.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        hashes = {x[0]: x[-2:] for x in list(csv.reader(f))[1:]}
    recorded = json.load(gzip.open(receipts / "fixtures.json.gz", "rb"))
    coverage = []
    jobs = {}
    kernels = {}
    with (
        patch.object(official, "SCRATCH", work),
        patch.object(ext, "WORK", work / "extension"),
    ):
        for tag, source in (
            ("official", official.program),
            ("expanded", expanded.combined),
        ):
            path, identity = source()
            kernels[tag] = identity
            proc = JS(path)
            try:
                for i, t in enumerate(tickets):
                    if t["kernel"] != tag:
                        continue
                    j = t["jobs"]
                    n = t["trials"]
                    s = t["seed"]
                    expected = proc(j, n, s)
                    received = proc.last_bytes[len(b'{"values":') : -1]
                    proof = hashlib.sha256(received).hexdigest()
                    require(
                        hashes[t["case"]] == [proof, t["sourceFileSHA256"]],
                        "independent original mismatch",
                    )
                    accept = [ix for ix, o in enumerate(j) if allowed(o, n)]
                    attacks = [
                        ix
                        for ix, o in enumerate(j)
                        if any(
                            v.get("kind") == "attack" for tr in o["turns"] for v in tr
                        )
                    ]
                    direct = [
                        ix
                        for ix, o in enumerate(j)
                        if len(o["turns"]) == len(o["turns"][0]) == 1
                        and o["turns"][0][0]["kind"] in ("save", "auto")
                        and not o["turns"][0][0].get("scc")
                    ]
                    require(
                        sorted(accept + attacks + direct) == list(range(len(j))),
                        "reclassify",
                    )
                    coverage.append(
                        dict(
                            ticket=i,
                            physics=tag,
                            rows=len(j),
                            attacks=len(attacks),
                            analytical=len(direct),
                            accepted=len(accept),
                            proof=proof,
                            n=n,
                        )
                    )
                    if accept or i == 1:
                        indices = accept or attacks
                        jobs["ticket" + str(i)] = dict(
                            jobs=[j[k] for k in indices],
                            values=[expected[k] for k in indices],
                            trials=n,
                            seed=s,
                            indices=indices,
                        )
                    if i == 1:
                        # Fresh, preregistered seed and two genuine AC/count variants.
                        for a, seed in enumerate((31879427, 52109407)):
                            jobs["new" + str(a)] = dict(
                                jobs=j, values=proc(j, n, seed), trials=n, seed=seed
                            )
                if tag == "official":
                    for name, v in recorded["reference"].items():
                        require(
                            serial(proc(v["jobs"], v["trials"], v["seed"]))
                            == serial(v["values"]),
                            "changed JS reference " + name,
                        )
                        jobs[name] = v
                    for number, (start, stop, seed) in enumerate(
                        [(8, 42, 412901), (48, 121, 875113)]
                    ):
                        j = recorded["pools"]["eligible"]["8192"][start:stop]
                        jobs["extra" + str(number)] = dict(
                            jobs=j, trials=8192, seed=seed, values=proc(j, 8192, seed)
                        )
            finally:
                proc.close()
    require(
        len(coverage) == 7
        and sum(r["rows"] for r in coverage) == 189
        and len(jobs) == 12,
        "new scope",
    )
    info = dict(
        archive=checksum(archive),
        kernel=kernels,
        checkedEdition=q["actual_device"],
        previousPhysics=q["physics"],
        priorSources=q["source_sha256"],
        priorThreshold=q["min_jobs"],
        priorShare=q["minimum_share"],
        treeHasQualification=(LOCAL / "qualification.json").is_file(),
        coverage=sorted(coverage, key=lambda v: v["ticket"]),
        rankEligible=False,
    )
    (out / "prior.json").write_bytes(encode(info))
    (out / "cases.json").write_bytes(encode(jobs))
    sub = out / "local_dice"
    sub.mkdir()
    for name in (
        "__init__.py",
        "plan.py",
        "adapter.py",
        "gpu.py",
        "opencl.py",
        "roll.cl",
        "roll_shared.h",
    ):
        shutil.copyfile(LOCAL / name, sub / name)
    for name in (
        "devices.py",
        "packet.py",
        "placement.py",
        "spool_bench.py",
        "spool.cpp",
        "column.cpp",
        "joint.py",
        "ice.inc",
        "native_time.hpp",
        "dice_cpu.cpp",
    ):
        shutil.copyfile(HERE / name, out / name)
    for name in ("actors.txt", "all.txt", "digests.json"):
        shutil.copyfile(ROOT / "docs/work-notes/native-20261229" / name, out / name)
    (out / "held.txt").write_bytes(
        b"".join((out / "all.txt").read_bytes().splitlines(keepends=True)[196:])
    )
    shutil.copyfile(ROOT / "strength/physical_workers.py", out / "physical_workers.py")
    shutil.copyfile(
        ROOT / "tools/adventure_structures/host_compare.py", out / "host_compare.py"
    )
    print(kernels, q["physics"], checksum(out / "cases.json"))


if __name__ == "__main__":
    stage(*map(Path, sys.argv[1:5]))
