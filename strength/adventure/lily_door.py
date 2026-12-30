"""One paid attempt at T13. Audit the first decision after new information."""

import json
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_contact as session
else:
    import lily_contact as session

HERE = Path(__file__).parent


def instrument(out):
    f = session.bind(out)
    s = f.read_text()
    for old, new in (
        (
            "  out.door = 1;",
            """  function selection(option){
    return option?[option.method,option.who.id,option.value??option.who.card.skill[option.index],option.aid]:null
  }
  out.selected=selection(selected);
  out.tool=selection(entrance(c.actors,{...conditions,quietOnly:true}));
  out.door = 1;""",
        ),
        (
            "c.note('tower-door', who.id, method, roll);\n    opened = roll + (value ?? who.card.skill[index]) >= 15;",
            """const modifier = value ?? who.card.skill[index];
    const face = conditions.firstPass ? Math.max(1,15-modifier) : roll;
    if (conditions.firstPass) assert.ok(face <= 20 && out.tries===1);
    c.note('tower-door',who.id,method,face,conditions.firstPass?'conditional-success':'observed');
    opened = face+modifier>=15;""",
        ),
    ):
        require(s.count(old) == 1, "other entry conditions")
        s = s.replace(old, new)
    f.write_text(s)
    return f


def run(people, volume, previous_work, out, n, ids, reps):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, previous_work, out)
        ),
        "external directory only",
    )
    previous = session.previous
    roster = previous.old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "wrong replay",
    )
    contract = previous_work / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((previous.old.PUBLIC / "evidence.json").read_bytes())[
            "assignments"
        ],
        "unbound roster",
    )
    require(
        len(set(ids)) == len(ids)
        and all(type(k) is int and 0 <= k < 570 for k in ids)
        and type(reps) is int
        and 1 <= reps <= 16,
        "missing indices",
    )
    hook = instrument(out)
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_gate.mjs"),
                str(volume),
                str(people / "party.json"),
                str(hook),
                str(contract),
                str(out / f"{i}.part"),
                json.dumps(ids[i::n]),
                str(reps),
            ],
            timeout=2900,
        )
        for i in range(n)
    ]
    for z in run_jobs(jobs, n):
        require(
            z.exitcode == 0 and not z.timed_out and not z.error,
            z.key + " " + z.stderr.decode()[-420:],
        )
