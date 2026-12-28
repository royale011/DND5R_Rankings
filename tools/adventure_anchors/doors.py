"""Use independent prior opening conditions to check high-history compression and timing."""

import json
import lzma
import sys
from pathlib import Path

import archive
import dispatch
import paired
import tape

from strength.adventure import vault_report as ref
from strength.adventure import vault_shield as source
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT, checksum


def target():
    folder = ref.PUBLIC
    require(
        checksum(folder / ref.TAPE) == json.loads((folder / "evidence.json").read_bytes())["tape"],
        "changed work",
    )
    with lzma.open(folder / ref.TAPE) as fd:
        table = {key: r for s, key, r in map(json.loads, fd) if s == "shields"}
    samples = list(source.cases(source.rejoin.frozen(), ["hidden"]))
    expected = {
        (level, mode, n)
        for level in (9, 10)
        for mode in ("square", "alternating")
        for n in (*range(1, 33), *range(310001, 310033))
    }
    require(
        len(samples) == 256 and {(q["level"], q["lane"], q["seed"]) for q in samples} == expected,
        "unpaired",
    )
    samples.sort(key=lambda q: (q["level"], q["lane"], q["seed"]))
    out = []
    driver = digest(source.driver())
    for q in samples:
        v = table[digest(q)]
        require(
            v["code"] == ref.PROGRAMS["shields"][1]
            and v["driver"] == driver
            and v["rankEligible"] is False,
            "wrong shield",
        )
        out.append((q, {"q": q, **{k: x for k, x in v.items() if k not in ("driver", "code")}}))
    return out


def setup(work):
    root = work / "2E"
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    root.mkdir(parents=True, exist_ok=True)
    prog = root / "vault" / ref.PROGRAMS["shields"][1]
    if not prog.exists():
        require(source.build(root) == prog, "wrong code")
    verify_bundle(prog, prog.name)
    tasks = [(prog, q, v, "shield") for q, v in target()]
    packet = archive.export(
        work, "2E", root, tasks, "doors.mjs", {"doors.mjs": source.driver().encode()}
    )
    (root / "catalog.json").write_bytes(encode([packet]))


def exercise(work, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new")
    setup(work)
    for label, reverse in [("priorOrder", False), ("otherOrder", True)]:
        dst = out / label
        doc = paired.one(
            work, "2E", dst, 1, reverse, upgrade=dispatch.derive, series=True, broader=True
        )
        require(len(doc["jobs"]) == 256, "single requests only")
        # Never depend on another ruler or level in the same storage block.
        groups = [
            ("2E", dst, i, [f"row-{t}-0.json.gz" for t in range(i, i + 64)])
            for i in range(0, 256, 64)
        ]
        receipts = [tape.bench(test) for test in groups]
        (dst / "blocks.json").write_bytes(encode(receipts))
        print(label, [r[6] for r in receipts], flush=True)


if __name__ == "__main__":
    exercise(*map(Path, sys.argv[1:3]))
