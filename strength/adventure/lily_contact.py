"""Bind the active T7 visit to the original actors, damage, releases and two waves.
The historical hearing remains reproducible without reading new assumptions.
"""

import json
from pathlib import Path

from strength.adventure import lily_meeting as previous
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent


def verify():
    refs = json.loads((HERE / "lily_belief.json").read_bytes())
    require(len(refs) == 15, "unreviewed trust rule")
    for k, value in refs.items():
        require(digest(read(*k.split("#"))) == value, "changed rule: " + k)
    return digest(refs)


def bind(output):
    require(
        not output.exists() and not output.resolve().is_relative_to(ROOT.resolve()),
        "external directory",
    )
    verify()
    output.mkdir()
    hook = previous.visit.build(output / "scene")
    text = hook.read_text()
    for a, b in (
        (
            "import {fresh} from './lily_witness.mjs';",
            "import {terms} from './lily_belief.mjs';",
        ),
        (
            "out.ilmar = Number(ask(c, 'Ilmar', 17));",
            "out.ilmar = Number(conditions.initialCommunication && ask(c,'Ilmar',17));",
        ),
        ("if (!fresh(c,out,conditions,ask))", "if (!terms(c,out,conditions))"),
        (
            "  c.spend(60);\n  c.note('separation-observed');",
            "  c.note('separation-observed');",
        ),
    ):
        require(text.count(a) == 1, "reread field hook " + a)
        text = text.replace(a, b)
    # Retain the transfer point *before* the old verdict runs. Do not break
    # a fourth portrait in a branch which only identified three people.
    cut = text.index("  const paid = encounter(cards, hand, site, seed, 'later');")
    end = text.index("\n}", cut)
    text = (
        text[:cut]
        + """  if(capture)capture({hand,site,postAt:accountedAt});
  return result;"""
        + text[end:]
    )
    hook.write_text(text)
    (hook.parent / "lily_belief.mjs").write_bytes(
        (HERE / "lily_belief.mjs").read_bytes()
    )
    previous.team.resolver.build(output / "rescue")
    for parent in ("scene", "rescue"):
        f = output / parent / "lily_panel.mjs"
        source = f.read_text()
        token = "seen: [true, true, true, true]"
        require(source.count(token) == 1, "check recognition")
        f.write_text(
            source.replace(token, "seen: site.identified ?? [true,true,true,true]")
        )
    return hook


def launch(
    people, volume, previous_work, out, n, *, scope="sample", reps=16, policies=None
):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, previous_work, out)
        ),
        "external paths",
    )
    census = previous.old.old.roster
    require(
        census.signature(volume, census.hands.lily_people.load(people))
        == census.audit(),
        "changed field",
    )
    contract = previous_work / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((previous.old.PUBLIC / "evidence.json").read_bytes())[
            "assignments"
        ],
        "changed cantrips",
    )
    ids = {"sample": previous.seats(), "full": list(range(570))}[scope]
    require(type(reps) is int and 1 <= reps <= 16, "unregistered openings")
    hook = bind(out)
    menu = (
        policies
        if policies is not None
        else ["heard", "ask", "backed", "noSource", "spring"]
    )
    require(menu and len(menu) == len(set(menu)), "duplicate conditions")
    (out / "conditions.json").write_text(
        json.dumps(
            {"scope": scope, "reps": reps, "policies": menu, "ids": ids},
            separators=(",", ":"),
        )
    )
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_contact.mjs"),
                str(volume),
                str(people / "party.json"),
                str(hook),
                str(contract),
                str(out / f"{i}.part"),
                json.dumps(ids[i::n]),
                str(reps),
                json.dumps(menu),
            ],
            timeout=3200,
        )
        for i in range(n)
    ]
    for z in run_jobs(jobs, n):
        require(
            z.exitcode == 0 and not z.error and not z.timed_out,
            z.key + " " + z.stderr.decode()[-520:],
        )
