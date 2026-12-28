"""Compare wall latency in balanced mode, with the expensive event digests collected separately."""

import sys
from pathlib import Path

import bridge
import procession

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT


def plan():
    # 32 timed tasks. Both editions and a balanced schedule of actions. Not a frequency claim.
    q = bridge.camp.questions()
    return [(tag, x) for x in (q[:8] + q[9:17]) for tag in bridge.BASE]


def durations(trial, verified, when):
    out = []
    for group in trial["batches"]:
        rows = []
        for name, seconds, r, proof in group["results"]:
            key = (name, digest(r["q"]))
            require(r == verified[key][0] and proof is None, "wrong receipt")
            rows.append([name, digest(r["q"]), seconds, digest(r)])
        out.append({"wall": group["wall"], "rows": rows})
    return {"mode": when, "driver": trial["runner"], "groups": out}


def run(root, out, legacy):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "fresh outside")
    src = bridge.prepare(root)
    new = procession.build(root)
    ref = bridge.validate(bridge.json.loads((legacy / "result.json").read_bytes()))
    jobs = plan()
    require(len(jobs) == 32 and len({digest(v) for v in jobs}) == 32, "plan changed")
    rows = []
    for i, when in enumerate(("prior", "sparse", "sparse", "prior")):
        trial = bridge.batch(
            src if when == "prior" else new, out / str(i), False, jobs, src["camp"]
        )
        rows.append(durations(trial, ref, when))
        (out / "clock.json").write_bytes(encode(rows))
    print([r["groups"][0]["wall"] for r in rows])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
