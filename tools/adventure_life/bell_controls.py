"""Alternate-grid episodes and strict resistance at the only charge. No virtual kills."""

import gzip
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from bell_check import check, digest, encode, read, require, root, verify_bundle


def batch(src, j):
    return __import__("json").loads(gzip.decompress((src / f"{j}.gz").read_bytes()))


def run(version, label):
    here = Path(__file__).parent
    program = read(root / version / "made.json")
    a = root / version / program["chapter"]
    b = root / version / program["strict"]
    for folder in (a, b):
        verify_bundle(folder, folder.name)
    rules = b / "adventure/chime_rules.mjs"
    require(
        (a / "adventure/chime_rules.mjs").read_bytes() == rules.read_bytes(),
        "unexpected resolution code",
    )
    old = (a / "adventure/dismantle_combat.mjs").read_text()
    require(
        old.replace("policy:'chapter'", "policy:'strict'")
        == (b / "adventure/dismantle_combat.mjs").read_text(),
        "combat setup differs",
    )
    d = (a / "adventure/dismantle.mjs").read_text()
    require(
        len([k for k in d.splitlines() if "ruler" in k]) == 4
        and "return ds[1]+(ruler==='alternating'?extra:0)" in d,
        "new geometry dependency",
    )
    plans = read(root / "permissions.json")["cards"]
    base = read(a / "packet.json")
    requests = read(root / "bell/cases.json")
    audit = read(root / (label + "-audit.json"))
    require(
        audit["source"] == a.name
        and audit["conditions"] == ["square", "updated", "release"],
        "unverified episode",
    )
    checks = Counter()
    cast = []
    samples = []
    source = []
    for j, q in enumerate(requests):
        original = batch(root / label, j)
        require(len(original) == 25, "missing member")
        for z in original:
            t = z["tags"]
            identity = (
                "Ref"
                if z["id"] == "Ref"
                else next(r["name"] for r in plans if r["id"] == z["id"])
            )
            source.append([j, (identity, t["behind"], z["id"]), digest(z)])
            hit = z["report"]["ch"]
            if hit is not None:
                cast.append(hit)
            m = z["window"]["grid"]
            checks["gridReads"] += m["reads"]
            checks["withDifference"] += int(bool(m["changed"]))
            checks["differences"] += m["changed"]
        # Verify the whole opening in which a single displacement changed
        # anywhere and two unperturbed openings. Every other executed grid
        # comparison provably returned the same distance, not merely the same score.
        if j not in {0, 143} and not any(
            z["window"]["grid"]["changed"] for z in original
        ):
            continue
        with TemporaryDirectory(dir=root) as temp:
            subprocess.run(
                [
                    "node",
                    a / "adventure/field_run.mjs",
                    root / "bell/cases.json",
                    temp,
                    str(j),
                    str(j + 1),
                    "release-alt",
                    "updated",
                ],
                check=True,
            )
            alt = batch(Path(temp), j)
            for v, w in zip(original, alt, strict=True):
                require(
                    w["tags"]["ruler"] == "alternating"
                    and w["report"]["q"]["ruler"] == "alternating",
                    "wrong grid",
                )
                check(
                    w,
                    q,
                    "chapter",
                    plans,
                    base,
                    later=version in ("check-g", "check-h", "check-i"),
                )
                samples.append([j, digest(v), digest(w)])
                checks["reruns"] += 1
                w["tags"]["ruler"] = w["report"]["q"]["ruler"] = "square"
                if v != w:
                    checks["recordDiff"] += 1
                    require(v["window"]["grid"]["changed"], "unexpected ruler read")
                    checks["finalChange"] += int(
                        v["report"]["won"] != w["report"]["won"]
                    )
                    checks["accountChange"] += int(v["final"] != w["final"])
                    checks["effectChange"] += int(v["seen"] != w["seen"])
    require(digest(source) == audit["trace"], "stale payments")
    import json

    answer = json.loads(
        subprocess.check_output(
            ["node", here / "bell_counter.mjs", rules], input=encode(cast)
        )
    )
    require(len(answer) == len(cast) and cast, "missing payment")
    count = Counter(r["outcome"] for r in answer)
    output = dict(
        eligible=False,
        main=a.name,
        alternative=b.name,
        trace=audit["trace"],
        control=digest([cast, answer]),
        strict=count,
        grid=checks,
        alternate=digest(samples),
        reran=sorted(set(i for i, *_ in samples)),
    )
    (root / (label + "-controls.json")).write_bytes(encode(output))
    print(output, flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
