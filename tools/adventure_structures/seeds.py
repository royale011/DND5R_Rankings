"""Fresh openings, matched across both rulers and three costs. No benefit imputed to an unsupported continuation."""

import dataclasses
import gzip
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cases
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def run(home, cache, work, dest, *, follow=False):
    cases.restrict(work)
    work.mkdir()
    rows, _ = cases.library.validate(cache, "2E", cases.branch.CACHE)
    specs = [dict(rows[i]["request"]) for i in (192, 206)]
    require(
        specs[0]["seed"] == 12
        and specs[1] == dict(specs[0], lane="alternating")
        and specs[0]["lane"] == "square",
        "unpaired rulers",
    )
    # The single-seed recovery probe can substitute another reserve only when
    # its independent return encounter is certified. Do not extrapolate it.
    template = (home / "2E.mjs").read_text()
    start = template.index(" if(record.unbound){")
    end = template.index(" const journal=delta.close();", start)
    source = (
        template[:start]
        + """ if(record.unbound)return {q,unresolved:'reserve',at:record.trigger,journal:delta.close()};
"""
        + template[end:]
    )
    if follow:
        # Same recorded, conditional Wight response. This is a sensitivity
        # run only. Require the entire prefix and the actual low-alert visit.
        anchor = "q.detail.kind==='Wight'&&q.seed===12&&q.level===9"
        require(template.count(anchor) == 1, "changed recovery")
        source = template.replace(
            anchor,
            "q.detail.kind==='Wight'&&Number.isInteger(q.seed)&&q.seed>=1&&q.seed<=33&&q.seed!==12&&q.level===9",
        )
    program = work / "independent.mjs"
    program.write_text(source)
    jobs, _ = cases.build_jobs(cache, home, work, [192, 206], "map")
    require(len(jobs) == 2, "probe group")
    pending = []
    for seed in [*range(1, 12), *range(13, 34)]:
        for job in jobs:
            (q,) = json.loads(job.argv[-1])
            require(
                not q["resume"] and q["q"] == specs[int(job.key) == 206], "wrong start"
            )
            for side in ("none", "old", "new"):
                tag = f"{seed}-{q['q']['lane']}-{side}"
                loc = work / tag
                loc.mkdir()
                x = {**q, "folder": str(loc), "q": dict(q["q"], seed=seed)}
                argv = list(job.argv)
                argv[2] = str(program)
                argv[-1] = encode([x]).decode()
                pending.append(
                    dataclasses.replace(
                        job, key=tag, argv=argv, env={**job.env, "PRELUDE": side}
                    )
                )
    start = time.perf_counter()
    output = cases.run_jobs(pending, 16)
    elapsed = time.perf_counter() - start
    stats = []
    problems = Counter()
    for r in output:
        if r.error or r.timed_out or r.exitcode:
            errors = r.stderr.decode(errors="replace").splitlines()
            code = next((s[:120] for s in errors if "Error:" in s), "unknown fault")
            problems[code] += 1
            if problems[code] == 1:
                print(
                    "fault", r.key, r.stderr.decode(errors="replace")[-660:], flush=True
                )
            continue
        seed, lane, side = r.key.split("-")
        for label in ("team", "parent"):
            f = work / r.key / (label + ".gz")
            raw = json.loads(gzip.decompress(f.read_bytes()))
            require(
                raw["q"] == dict(specs[lane == "alternating"], seed=int(seed)),
                "wrong seed",
            )
            brief = {
                "seed": int(seed),
                "lane": lane,
                "side": side,
                "role": label,
                "proof": digest(raw),
            }
            if "unresolved" in raw:
                stats.append(dict(brief, unresolved=raw["unresolved"], clock=raw["at"]))
                continue
            z = raw["record"]
            (wizard,) = [a for a in z["final"] if a["id"] == "wizard"]
            p = z["probe"]
            grant = p["opening"]["grant"]
            require(
                (grant is None) == (side == "none")
                and z["rankEligible"] is False
                and p["opening"]["side"] == side,
                "wrong resource",
            )
            stats.append(
                dict(
                    brief,
                    reopened=bool(raw["changed"]),
                    clock=z["at"],
                    faces=[] if not grant else grant["faces"],
                    finalHD=p["hd"],
                    wizardHP=wizard["hp"],
                    wizardDead=wizard["dead"],
                    deaths=sum(x["dead"] for x in z["final"]),
                    key=z["proof"]["custodian"] if z["proof"] else None,
                    actions=digest(z["turns"]),
                    injury=digest(z["injury"]),
                )
            )
    print(
        "processed",
        len(stats),
        "positions",
        len(pending),
        "jobs",
        elapsed,
        dict(problems),
        flush=True,
    )
    if problems:
        raise ValueError("incomplete. Inspect physical runner errors")
    verify(stats)
    dest.write_bytes(
        encode(
            {
                "conditionalReserve": follow,
                "rankEligible": False,
                "seconds": elapsed,
                "program": checksum(program),
                "rows": stats,
            }
        )
    )


def verify(stats):
    group = defaultdict(dict)
    for r in stats:
        group[r["seed"], r["role"], r["lane"]][r["side"]] = r
    require(len(stats) == 384 and len(group) == 128, "missing starts")
    for rows in group.values():
        require(set(rows) == {"none", "old", "new"}, "duplicates")
        if all("faces" in v for v in rows.values()):
            require(rows["new"]["faces"][:2] == rows["old"]["faces"], "changed dice")
    for lane in ("square", "alternating"):
        groups = [t for k, t in group.items() if k[2] == lane]
        valid = [t for t in groups if all("faces" in v for v in t.values())]
        print(
            lane,
            len(groups),
            len(valid),
            {
                k: sum(r["new"][k] != r["old"][k] for r in valid)
                for k in ["wizardDead", "deaths", "key", "actions", "finalHD"]
            },
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), follow=sys.argv[5:] == ["follow"])
