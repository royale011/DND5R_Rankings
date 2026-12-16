"""For each prefix change one enemy decision, holding the shared survey,
actual self-care and the two-person trip fixed on both sides."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import vigil_prepare as medicine
from .aid_edition import seal
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def schedule(groups):
    prefix = {}
    for m, _, cases in medicine.shared.main.groups():
        for arm, _, r in cases:
            a = r["after"]
            h = a["reach"]["hand"]
            observed = (
                h
                and (
                    h["signals"][0]["sight"]
                    or h["signals"][0]["blind"]
                    or h.get("control")
                )
            ) or any("B13-gem" in v[4] for v in a["falls"])
            prefix[m, arm, r["prior"]["seed"]] = "watch" if observed else "suspect"
    for m, ref, uid, chart, native, rows in groups:
        samples = []
        for arm, policy, q, p in rows:
            if policy != "pair":
                continue
            ask = deepcopy(q)
            defence = prefix[m, arm, q["world"]["seed"]]
            ask["world"]["situation"]["vigil"] = defence
            samples.append((arm, defence, ask, p))
        yield m, ref, uid, chart, samples


def version(groups):
    return digest(
        [sha((HERE / "vigil_contrast.py").read_bytes()), medicine.protocol(groups)]
    )


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external control",
    )
    out.mkdir(exist_ok=True, parents=True)
    groups = list(medicine.shared.schedule())
    tag, headers = json.loads((src / "complete.json").read_bytes())
    require(tag == digest(medicine.protocol(groups)), "wrong care")
    for native in {g[4] for g in groups}:
        clone(src, out, native)
    heads = []
    for (m, ref, _, _, samples), (grid, side, _, uid, _) in zip(
        schedule(groups), headers, strict=True
    ):
        require((m, ref) == (grid, side), "wrong team")
        files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
        program = seal(out, files)
        require(program.name == uid, "enemy policy must be an input")
        stamps = []
        for i in range(0, len(samples), 60):
            jobs = [q for _, _, q, _ in samples[i : i + 60]]
            dest = out / f"{uid}-{i}.json"
            if not dest.exists():
                result = medicine.shared.main.parent.transport.jobs(
                    program, jobs, workers
                )
                write(dest, encode([digest(jobs), digest(result), result]))
            a, b, data = json.loads(dest.read_bytes())
            require(
                a == digest(jobs) and b == digest(data) and len(data) == len(jobs),
                "corrupt control",
            )
            stamps.append([a, b])
            print(m, ref, i + len(data), len(samples), flush=True)
        verify_bundle(program, uid)
        heads.append([m, ref, uid, uid, stamps])
    write(out / "complete.json", encode([version(groups), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers)
