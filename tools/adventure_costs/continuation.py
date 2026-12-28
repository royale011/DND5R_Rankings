"""Independent forks, a conditional two-hand continuation, and reverse sequencing."""

import time

import batch
import bench
import meeting
import openings
import play
import receipts

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def independent(f, src, out, subject):
    # Each branch gets its own real prelude and campaign clock. Same clocks,
    # choices, and scheduled idle time as direct play; no checkpoint call.
    units = [((i,), hand) for ids, hand in bench.tasks("3A") for i in ids]
    bench.execute(f, src, out, "3A", subject, units, per=4)


def minimal():
    return [(pair, c) for pair, c in bench.tasks("3A", groups=True) if c[1] in (0, 2)]


def eligibility(rows, day):
    require(day == "3A" and len(rows) == 6, "different roster")
    # Closed action set. Never use this for changed pre-battle preparations,
    # spell options, equipment or resource reservations.
    for a, b in [(0, 1), (0, 3), (0, 4), (2, 5)]:
        require(rows[a] == rows[b], "different effects")


BUNDLE = "12ee3fd427e185c86e0a134e5821b055e4e0d496fb71a7ab2a48545b4ade9dbe"


def authorize(program, subject, expected):
    require(
        expected is not None and expected.get(subject) == program,
        "unverified program or capabilities",
    )


def resume(f, src, out, subject, entries, *, proof):
    authorize(checksum(src / "setup.json"), subject, proof)
    t0 = time.perf_counter()
    trial = bench.execute(f, src, out, "3A", subject, minimal(), per=1)
    archive = play.read(f / "catalog.json")
    old = {}
    ledger = {}
    witnesses = {}
    for pair, hand in minimal():
        for i in pair:
            old[i, hand] = play.data(batch.file(out, i, hand))
    for pair, target in bench.tasks("3A"):
        base = (0, 2 if target[1] in (2, 5) else 0, 0, 0)
        for i in pair:
            k = i if i < 516 else i - 56
            x = old[k, base]
            outcome = x["value"]
            require(
                outcome["q"] == archive[k]["request"]
                and archive[k]["unit"] == archive[i]["unit"],
                "different prelude",
            )
            witnesses[i, target] = [k, base, x["id"], x["signature"]]
            if i != k:
                j = outcome["journal"]
                offer = meeting.after_order(
                    outcome["q"],
                    archive[i]["request"],
                    j["tests"][0] if j["tests"] else None,
                    j["initial"],
                    j["mode"],
                )
                require(
                    offer and x["policy"] == offer[-1]["team"],
                    "different deployment, retain independent return",
                )
                outcome = meeting.own_plan(outcome, archive[i]["request"], offer)
            team, gaps = openings.expand(
                openings.own(entries, i, target), x["identity"], x["labels"]
            )
            require((i, target) not in ledger, "duplicate")
            ledger[i, target] = [
                team,
                gaps,
                outcome["journal"],
                outcome["record"]["treatment"]["fees"],
                outcome["record"]["report"]["actors"],
                receipts.road_value(outcome["record"]),
                outcome["checks"],
                outcome["probe"],
                x.get("power"),
                x["policy"],
            ]
    seconds = time.perf_counter() - t0
    require(len(ledger) == 192, "missing outcome")
    return trial, seconds, (ledger, witnesses)


def confirm(folder, record):
    ledger, witnesses = record
    require(
        set(ledger)
        == set(witnesses)
        == {(i, h) for ids, h in bench.tasks("3A") for i in ids},
        "incomplete rejoin",
    )
    tracks = {}
    for (i, target), expected in ledger.items():
        u = play.data(batch.file(folder, i, target))
        original = u["value"]
        k, lead, motion, full = witnesses[i, target]
        if i == k:
            require(
                u["id"] == motion and (target != lead or u["signature"] == full),
                "anchor changed",
            )
        actual = [
            u["identity"],
            u["labels"],
            original["journal"],
            original["record"]["treatment"]["fees"],
            original["record"]["report"]["actors"],
            receipts.road_value(original["record"]),
            original["checks"],
            original["probe"],
            u.get("power"),
            u["policy"],
        ]
        require(expected == actual, ("personal context changed", i, target))
        base = (0, 2 if target[1] in (2, 5) else 0, 0, 0)
        require(
            tracks.setdefault((i, base), u["id"]) == u["id"],
            ("mechanical witness changed", i, target),
        )
    return digest(
        [[i, c, digest(x), witnesses[i, c]] for (i, c), x in sorted(ledger.items())]
    )


def entry(f, src, dest, subject):
    batch.check(dest)
    dest.mkdir()
    t = time.perf_counter()
    select = play.read(src / "setup.json")
    Q = play.read(f / "catalog.json")[500]
    kit = src / select["units"][Q["unit"]]
    verify_bundle(kit, kit.name)
    check = src / "3A.mjs"
    require(select["driver"]["3A"] == checksum(check), "different driver")
    policy = check.read_text()
    program = (
        policy[: policy.index("const decision=delta.post")]
        + """
const {executionCoverageFor}=await load('steading_turns');
send(job.file,[seat.witness(t.party),t.party.actors.map(m=>[m.id,JSON.stringify(executionCoverageFor(m).unboundPrepared.map(g=>g.resource))])]);
}
"""
    )
    driver = dest / "offer.mjs"
    driver.write_text(program)
    jobs = []
    for h in range(6):
        who = (0, h, 0, 0)
        q = bench.exercise.config(Q, 500, who, "team", batch.file(dest, 500, who), kit)
        jobs.append(
            Job(
                str(h),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(driver),
                    str(kit),
                    encode([[q]]).decode(),
                ],
                env={
                    "ACTOR_POLICY": subject,
                    "CARE_SCOPE": "reach",
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
                timeout=120,
            )
        )
    for r in run_jobs(jobs, 6):
        require(
            not r.error and not r.timed_out and not r.exitcode, r.stderr.decode()[-420:]
        )
    people = {}
    index = {}
    for h in range(6):
        who = (0, h, 0, 0)
        crew, gaps = play.data(batch.file(dest, 500, who))
        ids = []
        for actor, note in zip(crew, gaps, strict=True):
            person = [actor[:3], note]
            name = digest(person)
            people[name] = person
            ids.append(name)
        index[batch.key(500, who)] = ids
    return {"entries": index, "people": people}, time.perf_counter() - t
