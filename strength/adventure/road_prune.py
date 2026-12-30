"""Check whether a 3A interceptor in transit or at a post actually asks for a spell list.
A missing read is enforced by a sentinel, never by returning an empty menu.
"""

from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.storage import ROOT

THIN = "698052bfed42d0c7e693d52a6bfc44aa4ebcdd8764cfb045507bf9f86fbc6a97"


def build(base, work):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and base.name == THIN,
        "wrong program",
    )
    work.mkdir(exist_ok=True, parents=True)
    files = opened(base)
    slot = "adventure/steading_turns.mjs"
    install(
        files,
        slot,
        [
            (
                "function view(i){const p=pcs[i]",
                """const unread=Object.freeze(new Proxy([],{
   get(){throw Error('unsafe elision: inspected a spell');}
 }));
 function view(i,internal=false){const p=pcs[i]""",
            ),
            (
                "  return freeze({at:clock(),id:p.id,order:",
                """  const quiet=internal && p.node!=='camp' && orders[p.id].goal==='intercept'
      && orders[p.id].main!=='wait' && !orders[p.id].mapHandling && !foes.length
      && !(i===1&&clock()>=9680&&clock()<9870) && illuminated(p)
      && !ally.some(t=>t.visible && (t.down||t.needsHealing)&&!t.dead);
  if(internal)menuCounts[quiet?1:0]++;
  return freeze({at:clock(),id:p.id,order:""",
            ),
            (
                "spells:Object.keys(data.spells).filter(n=>BOUND.has(n)&&spellReady(i,n)),weapons,",
                "spells:quiet?unread:Object.keys(data.spells).filter(n=>BOUND.has(n)&&spellReady(i,n)),weapons,",
            ),
            (
                "const v=view(i);let choice=chooseSteading(v);",
                "const v=view(i,true);let choice=chooseSteading(v);",
            ),
        ],
    )
    files[slot] = b"export const menuCounts=[0,0];\n" + files[slot]
    return seal(work, files)


def verify(table, control):
    require(
        table["rankEligible"] is False
        and table["detail"]["script"] == table["speed"]["script"]
        and table["reference"]["script"] == THIN,
        "unexpected edition",
    )
    avoided = total = events = 0
    results = [control["thin"]["rows"]] + [
        table[k]["rows"] for k in ("detail", "speed", "reference")
    ]
    require(all(len(x) == 16 for x in results), "missing mirrored road")
    for i, (original, detail, speed, reference) in enumerate(
        zip(*results, strict=True)
    ):
        require(
            all(
                v[0] == i and v[1] > 0 and v[2] == original[2]
                for v in (detail, speed, reference)
            )
            and detail[3][:-1] == original[3]
            and speed[3] == detail[3][-1:]
            and not reference[3],
            "different output or events",
        )
        tested, skipped = speed[3][0]
        require(
            type(tested) is int
            and type(skipped) is int
            and 0 < tested
            and 0 <= skipped,
            "unmeasured menu",
        )
        events += detail[3][0]["count"]
        total += tested + skipped
        avoided += skipped
    return {"total": total, "skipped": avoided, "events": events}


def measure(guided, out, n):
    import json
    import time

    from strength.adventure import light_road, light_witness, review_budget, road_reuse
    from strength.adventure.validation import digest, encode, verify_bundle
    from strength.physical_workers import Job, run_jobs

    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "new external destination",
    )
    out = out.resolve()
    out.mkdir(parents=True)
    base = road_reuse.build(
        guided / "units" / road_reuse.parent.posts.PACKS["XMM"], out
    )
    prior = light_road.build(base, out)
    fast = build(prior, out)
    samples = road_reuse.receipts(guided)
    report = {"rankEligible": False}
    for name, path in (("detail", fast), ("speed", fast), ("reference", prior)):
        verify_bundle(path, path.name)
        text = road_reuse.parent.posts.road_drivers.driver("field")
        if name == "detail":
            text += light_witness.TAIL.read_text()
        if name != "reference":
            text += "\nconsole.log(JSON.stringify((await load('steading_turns')).menuCounts));"
        program = out / (name + ".mjs")
        program.write_text(text)
        jobs = [
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(program),
                    str(path),
                    json.dumps(case["spec"]),
                ],
                env={"CONTACT_CONTROL": "continue"},
                timeout=500,
            )
            for i, case in enumerate(samples)
        ]
        start = time.perf_counter()
        results = run_jobs(jobs, n)
        elapsed = time.perf_counter() - start
        rows = []
        for i, (result, case) in enumerate(zip(results, samples, strict=True)):
            require(
                result.exitcode == 0
                and not result.stdout_truncated
                and not result.timed_out
                and not result.error,
                "incomplete replay",
            )
            value, *tail = map(json.loads, result.stdout.splitlines())
            require(encode(value) == encode(case), "changed observation")
            rows.append([i, result.elapsed, digest([value]), tail])
        report[name] = {"wall": elapsed, "rows": rows, "script": path.name}
    print(
        verify(report, json.loads((review_budget.PUBLIC / "events.json").read_bytes()))
    )
    (out / "timing.json").write_bytes(encode(report))


if __name__ == "__main__":
    import sys

    measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), int(sys.argv[3]))
