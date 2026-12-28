"""Six ninth-level cleric selections. Only the historical vault controller is in scope."""

import json
import subprocess
import sys
import time
from itertools import batched
from pathlib import Path

import branch
import ledger
import library
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

IDS = list(range(244, 372))
BASE = "Cleric:9:0:0:0:0"
FAMILIES = [f"Cleric:9:0:0:{n}:0" for n in range(6)]


def driver(cache):
    # An uninterrupted record with no probe is admissible only for these
    # two policies and only when the character never had a relevant option.
    script = branch.script(cache, "doors")
    edit = branch.edit
    script = edit(
        script,
        "if(mark)assert(mark.live&&(!mark.reading||mark.pos===mark.cut)",
        "if(mark&&mark.reading)assert(mark.live&&mark.pos===mark.cut",
    )
    script = edit(
        script,
        "   if(resume){",
        """   if(source&&!source.edge){
     const j=source.prior;
     assert(mode==='parent'&&j.mode==='team'&&!j.paid.length&&!j.tests.length);
     assert(!source.result.changed&&j.initial===0&&j.remaining===0);
     send(folder+'/parent.gz',{...source.result,journal:{...j,mode}});
     rates.push([mode,0,0]);
     continue;
   }
   if(resume){""",
    )
    script = edit(
        script,
        "     assert.equal(source.edge.at,result.journal.tests[0][1]);",
        """     source.result=result;
     if(source.edge)assert.equal(source.edge.at,result.journal.tests[0][1]);
     else assert(!trace.live&&!source.prior.tests.length&&!source.prior.paid.length);""",
    )
    return edit(script, " const s=source?.edge;", " const s=source?.edge??null;")


def build(cache, home):
    ledger.check_space(home, 1 << 29)
    home.mkdir()
    rows, _ = library.validate(cache, "doors", branch.CACHE)
    selected = {rows[i]["unit"] for i in IDS}
    require(
        len(selected) == 1 and all(rows[i]["request"]["level"] == 9 for i in IDS),
        "not one campaign",
    )
    raw = cache / selected.pop()
    direct = opened(raw)
    spec = json.loads(direct["doomvault.json"])
    root = home / "programs"
    root.mkdir()
    original = opened(raw.parent / spec["native"])
    packet = json.loads(original["packet.json"])
    subprocess.run(
        [sys.executable, "-B", Path(__file__).with_name("fresh_party.py"), home / "roster"],
        check=True,
    )
    fresh = home / "roster" / (home / "roster" / "signature").read_text()
    verify_bundle(fresh, fresh.name)
    updated = play.read(fresh / "packet.json")
    old = updated["selections"].copy()
    for n in FAMILIES[1:]:
        del old[n]
    require(updated | {"selections": old} == packet, "new source policies or roster")
    original["packet.json"] = encode(updated)
    expanded = seal(root, original)
    catalog = []
    for n, cleric in enumerate(FAMILIES):
        unit = {
            name: data.replace(spec["native"].encode(), expanded.name.encode())
            for name, data in direct.items()
        }
        old = unit["doomvault.mjs"].decode()
        key = ":0:0:0:0`,zone:'gatehouse'"
        replacement = ":0:0:${id==='cleric'?" + str(n) + ":0}:0`,zone:'gatehouse'"
        unit["doomvault.mjs"] = branch.edit(old, key, replacement).encode()
        info = json.loads(unit["doomvault.json"])
        info["picks"] = [cleric if s == BASE else s for s in spec["picks"]]
        info["scope"] = "9-only-compare"
        unit["doomvault.json"] = encode(info)
        baseline = seal(root, unit)
        test = branch.prepare(baseline, root)
        sel = updated["selections"][cleric]
        data = sel["profile"]
        catalog.append(
            {
                "key": cleric,
                "source": digest(sel),
                "direct": baseline.name,
                "trial": test.name,
                "weight": sel["familyWeight"],
                "dc": data["dc"],
                "known": [
                    s
                    for s in ("Banishment", "Dispel Magic", "Aid", "Healing Word")
                    if s in data["known"]
                ],
            }
        )
    (home / "direct.mjs").write_bytes((cache / "observers/doors.mjs").read_bytes())
    (home / "trial.mjs").write_text(driver(cache))
    result = {
        "catalog": catalog,
        "base": raw.name,
        "extended": fresh.name,
        "script": [checksum(home / (k + ".mjs")) for k in ("direct", "trial")],
        "rankEligible": False,
    }
    (home / "catalog.json").write_bytes(encode(result))
    print(catalog[0], flush=True)


def run(home, folder, resume, ids=IDS, workers=16):
    ledger.check_space(folder, 1 << 29)
    folder.mkdir()
    truth, proof = review.index(review.load(review.DEST))
    mode = "trial" if resume else "direct"
    names = ("team", "parent") if resume else ("parent", "team")
    meta = play.read(home / "catalog.json")
    require(checksum(home / (mode + ".mjs")) == meta["script"][int(resume)], "stale controller")
    jobs = []
    indices = []
    for n, data in enumerate(meta["catalog"]):
        p = home / "programs" / data[mode]
        verify_bundle(p, p.name)
        native = play.read(p / "doomvault.json")["native"]
        verify_bundle(p.parent / native, native)
        for batch in batched(ids, 4):
            directives = []
            for i in batch:
                out = folder / f"{n}-{i}"
                out.mkdir()
                q = truth[i]["request"]
                require(i in IDS and q["level"] == 9, "wrong roster")
                if resume:
                    directives.append({"folder": str(out), "q": q, "modes": names, "resume": True})
                else:
                    directives.extend(
                        {"file": str(out / (m + ".gz")), "mode": m, "q": q} for m in names
                    )
            args = [
                "node",
                "--v8-pool-size=1",
                str(home / (mode + ".mjs")),
                str(p),
                encode(directives).decode(),
            ]
            jobs.append(
                Job(
                    str(n) + "-" + str(batch[0]),
                    args,
                    env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                    timeout=270,
                )
            )
            indices.append((n, batch))
    t = time.perf_counter()
    records = run_jobs(jobs[::-1] if resume else jobs, workers)
    wall = time.perf_counter() - t
    bad = []
    evidence = []
    for (n, batch), result in zip(indices, reversed(records) if resume else records, strict=True):
        if result.error or result.exitcode or result.timed_out or result.stdout_truncated:
            bad.append([n, batch, result.stderr.decode(errors="replace")[-870:]])
            continue
        marks = (
            [json.loads(s)["cut"] for s in result.stdout.splitlines()]
            if resume
            else [None] * len(batch)
        )
        for i, mark in zip(batch, marks, strict=True):
            comparison = []
            for m in ("parent", "team"):
                report = play.data(folder / f"{n}-{i}" / (m + ".gz"))
                j = report["journal"]
                ledger.validate(j)
                rec = report["record"]
                require(
                    report["q"] == truth[i]["request"]
                    and j["mode"] == m
                    and rec["rankEligible"] is False,
                    "wrong opening",
                )
                a = ledger.identify(report)
                if not n and (a != proof[i, m, 0][0] or j != proof[i, m, 0][1]):
                    bad.append(
                        [
                            n,
                            i,
                            m,
                            "changed reference",
                            a == proof[i, m, 0][0],
                            j == proof[i, m, 0][1],
                        ]
                    )
                comparison.append(
                    {
                        "h": a,
                        "j": digest(j),
                        "at": rec["at"],
                        "passed": rec["passed"],
                        "stop": rec["stop"],
                        "trigger": j["tests"][0][1] if j["tests"] else None,
                        "tests": len(j["tests"]),
                        "paid": len(j["paid"]),
                        "healed": sum(p["received"] for p in j["paid"]),
                        "own": sum(p["self"] for p in j["paid"]),
                    }
                )
            evidence.append([n, i, comparison, mark])
    print(folder.name, round(wall, 3), len(evidence), len(bad), str(bad[:1])[:1000], flush=True)
    (folder / "index.json").write_bytes(
        encode(
            {
                "items": evidence,
                "bad": bad,
                "seconds": wall,
                "shared": resume,
                "workers": workers,
                "rankEligible": False,
            }
        )
    )
    require(not bad, "invalid family comparison")
    return evidence
