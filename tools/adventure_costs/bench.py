"""Fixed team benchmark: bind an independent source seat before any reuse."""

import json
import sys
import time
from dataclasses import replace
from itertools import batched
from pathlib import Path

import batch
import exercise
import play
import schedule

from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import run_jobs
from strength.storage import checksum

HERE = Path(__file__).parent
edit = exercise.edit
DAY = ("2A", "3A")
CATALOG = "716a830941f2c50850f9abff0594397ace39a97c92937bcbc5e1c19cd648a916"


def archive_ok(archive):
    require(
        checksum(archive / "catalog.json") == CATALOG, "starting conditions changed"
    )


def load(path):
    return json.loads(path.read_bytes())


def sources():
    points = [
        (
            "class/class-cleric.json",
            "/classFeature/37",
            "Potent Spellcasting",
            "6869843031fdc1e358b2a92931fac84606d06101e7c6a0b52ae443d91602ae9b",
        ),
        (
            "optionalfeatures.json",
            "/optionalfeature/1",
            "Agonizing Blast",
            "19a82324c70e848264c71f8591b877bad8b35aafaa92c6e980332c6260eb48e0",
        ),
    ]
    for file, pointer, name, signed in points:
        q = read(file, pointer)
        require(
            q["name"] == name and q["source"] == "XPHB" and digest(q) == signed,
            "recheck cantrip bonus",
        )
    return points


def correction(files):
    item = "adventure/steading_turns.mjs"
    rule = json.loads(files["adventure/steading-binding.json"])
    hero = rule["qualified"]
    priest = hero[rule["picks"][1]]
    lock = hero[rule["picks"][2]]
    require(
        priest["newInitialChoices"]["choices"]["blessedStrikes"]
        == "Potent Spellcasting"
        and "Sacred Flame" in priest["classCantrips"]
        and "Agonizing Blast" in lock["invocationRules"]
        and any(
            g.get("cantrip") == "Eldritch Blast|XPHB" and g["name"] == "Agonizing Blast"
            for g in lock["invocations"]["known"]
        ),
        "damage feature absent",
    )
    hands = json.loads(files["packet.json"])["selections"]
    for role, field in (("Cleric", 4), ("Warlock", 5)):
        require(
            [hands[f"{role}:11:0:0:{k}:0"]["profile"]["stat"][field] for k in range(6)]
            == [5, 5, 4, 5, 5, 4],
            "rebuild affected-hand list",
        )
    previous = files[item].decode()
    files[item] = edit(
        previous,
        "name==='Eldritch Blast'?5:name==='Sacred Flame'?5:0",
        "name==='Eldritch Blast'?r.actor.p.stat[5]:name==='Sacred Flame'?r.actor.p.stat[4]:0",
    ).encode()


def timing(program, day):
    if day == "2A":
        program = edit(
            program,
            "    seat.open(hand);",
            "    const opened=performance.now();let active,retained;seat.open(hand);",
        )
        program = edit(
            program, "async function town(q) {", "let t0,t1;async function town(q) {"
        )
        program = edit(
            program,
            "  const early=playGiants(",
            "  t0=performance.now();const early=playGiants(",
        )
        program = edit(
            program,
            "  const r=h.result();",
            "  t1=performance.now();const r=h.result();",
        )
        return edit(
            program,
            "    send(file,seat.town({q,record,journal:delta.close()},policy));",
            """    const ans=seat.town({q,record,journal:delta.close()},policy);
    const packed=performance.now();send(file,ans);
    console.log('timed '+JSON.stringify([t0-opened,t1-t0,packed-t1,performance.now()-packed]));""",
        )
    program = edit(
        program,
        "let job=batch[0],spec=job.q;",
        "const opened=performance.now();let action=0,pack=0,io=0;let job=batch[0],spec=job.q;",
    )
    program = edit(
        program,
        "  const x=t.result(),gaps=",
        "  const end=performance.now();const x=t.result(),gaps=",
    )
    program = edit(
        program,
        "send(job.file,answer);",
        "const packed=performance.now();pack+=packed-end;send(job.file,answer);io+=performance.now()-packed;",
    )
    program = edit(program, "p.enter();", "const deployed=performance.now();p.enter();")
    return edit(
        program,
        "console.log(JSON.stringify({...mapStats",
        """console.log('timed '+JSON.stringify([deployed-opened,performance.now()-deployed-pack-io,pack,io]));
console.log(JSON.stringify({...mapStats""",
    )


def prepare(archive, src, out, *, extras=None, accelerate=None):
    batch.check(out)
    archive_ok(archive)
    approved = load(src / "setup.json")
    require(digest(approved) == schedule.PROGRAM, "fresh source required")
    receipt = {"rules": sources(), "units": {}, "driver": {}, "rankEligible": False}
    out.mkdir()
    for k, h in approved["units"].items():
        if "2A/s1/" in k:
            continue
        day = "3A" if k.startswith("road/") else "2A"
        raw = opened(src / h)
        if day == "3A":
            correction(raw)
        if extras:
            extras[0](raw, day)
        if accelerate:
            accelerate[0](raw, day)
        receipt["units"][k] = seal(out, raw).name
    for day in DAY:
        runner = src / (day + ".mjs")
        require(checksum(runner) == approved["driver"][day], "other observer")
        text = timing(runner.read_text(), day)
        if extras:
            text = extras[1](text, day)
        if accelerate:
            text = accelerate[1](text, day)
        script = out / runner.name
        script.write_text(text)
        receipt["driver"][day] = checksum(script)
    (out / "setup.json").write_bytes(encode(receipt))
    return receipt


def tasks(day, small=False, groups=False):
    size = 4 if day == "2A" else 6
    ids = [a for a in batch.cases(day) if a[0] >= 96]
    if groups:
        require(day == "3A", "no equivalent plan")
        ids = ids[:8]
    if small:
        ids = [
            ids[k]
            for k in ([0, 6, 24, 40, 48, 53, 68, 80] if day == "2A" else [0, 2, 4, 7])
        ]
    return [(a, (0, h, 0, 0)) for a in ids for h in range(size)]


def makejobs(
    archive, source, out, day, subject, units, per, reverse=False, options=None
):
    archive_ok(archive)
    rows = play.read(archive / "catalog.json")
    key = load(source / "setup.json")
    require(
        day in DAY
        and key["rankEligible"] is False
        and checksum(source / (day + ".mjs")) == key["driver"][day],
        "changed driver",
    )
    require(
        len(units) == len(set(units))
        and all(
            all(
                rows[i]["day"] == day and rows[i]["unit"] == rows[pair[0]]["unit"]
                for i in pair
            )
            for pair, h in units
        ),
        "invalid route scope",
    )
    groups = {}
    for pair, hand in units:
        unit = rows[pair[0]]["unit"]
        ctrl = source / key["units"][unit]
        plan = [
            exercise.config(
                rows[i], i, hand, schedule.POLICY[day], batch.file(out, i, hand), ctrl
            )
            for i in pair
        ]
        groups.setdefault(unit, []).append(plan[0] if day == "2A" else plan)
    jobs = []
    for unit, values in sorted(groups.items()):
        path = source / key["units"][unit]
        verify_bundle(path, path.name)
        if reverse:
            values.reverse()
        for qs in batched(values, per):
            job = exercise.task(source, day, unit, qs, len(jobs))
            jobs.append(
                replace(
                    job, env={**job.env, "ACTOR_POLICY": subject, **(options or {})}
                )
            )
    return jobs


def execute(
    archive, source, out, day, subject, units, *, per=None, reverse=False, options=None
):
    start = time.perf_counter()
    batch.check(out)
    out.mkdir()
    per = per or (8 if day == "2A" else 3)
    jobs = makejobs(archive, source, out, day, subject, units, per, reverse, options)
    stage = time.perf_counter()
    results = run_jobs(jobs, 16)
    end = time.perf_counter()
    timers = []
    for r in results:
        require(
            not r.error
            and not r.timed_out
            and not r.exitcode
            and not r.stdout_truncated,
            (
                r.key,
                r.stderr.decode(errors="replace")[:780],
                r.stderr.decode(errors="replace")[-320:],
            ),
        )
        timers.extend(
            json.loads(line[6:])
            for line in r.stdout.splitlines()
            if line.startswith(b"timed ")
        )
    count = sum(len(q) for q, h in units)
    require(
        len(timers) == len(units) and len(list(out.glob("*.gz"))) == count,
        "incomplete output",
    )
    info = {
        "day": day,
        "setup": stage - start,
        "seconds": end - stage,
        "timing": timers,
        "jobs": [q.elapsed for q in results],
        "count": count,
        "packs": digest(load(source / "setup.json")),
        "scope": digest(units),
        "rankEligible": False,
    }
    (out / "time.json").write_bytes(encode(info))
    print(
        day,
        subject,
        out.name,
        count,
        round(end - stage, 3),
        [round(sum(row[c] for row in timers) / 1000, 2) for c in range(4)],
        flush=True,
    )
    return info


if __name__ == "__main__":
    task = sys.argv[1]
    cache, src, out = map(Path, sys.argv[2:5])
    if task == "setup":
        prepare(cache, src, out)
    else:
        day = sys.argv[5]
        execute(
            cache,
            src,
            out,
            day,
            sys.argv[6],
            tasks(day, task == "pilot"),
            reverse=task == "reverse",
        )
