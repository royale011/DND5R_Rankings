"""Ordinary entrants and support checks. Count the consumed gift and a retained die separately."""

import json
from pathlib import Path

from strength.adventure import lily_mind as sim
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
ARMS = ("plain", "force", "skill", "psi", "song", "pool", "repeat")
PARTICIPANTS = (
    "Ref",
    "Artificer",
    "Bard",
    "Bard/College of Eloquence/TCE",
    "Cleric",
    "Druid",
    "Fighter",
    "Monk/Warrior of Mercy/XPHB",
    "Ranger",
    "Ranger/Gloom Stalker/XPHB",
    "Rogue",
    "Rogue/Soulknife/XPHB",
    "Wizard",
    "build:战士 ／ 游侠：远程武器专家",
)


def sources():
    pins = json.loads((HERE / "lily_skills.json").read_bytes())
    require(
        len(pins) == 7
        and all(digest(read(*k.split("#"))) == h for k, h in pins.items()),
        "check support text",
    )
    return digest(pins)


def prepare(out):
    sources()
    game = sim.prepare(out)
    patch = sim.race.sim.patch
    room = game.parent
    (room / "lily_gifts.mjs").write_bytes((HERE / "lily_gifts.mjs").read_bytes())
    patch(
        game,
        [
            (
                "import {settle}",
                "import {charge} from './lily_gifts.mjs';\nimport {settle}",
            ),
            (
                "  out.door = 1;",
                "  c.mind.prepare(c,selected,conditions.inventory,!!out.diversion);\n  out.door = 1;",
            ),
            (
                "    result.opener=opener;",
                "    opener.benefit=conditions.mind.handoff();result.opener=opener;",
            ),
            (
                "settle(day,opening);apply(day,opening)",
                "settle(day,opening);charge(day,opening);apply(day,opening)",
            ),
        ],
    )
    patch(
        room / "lily_panel.mjs",
        [
            (
                "import { ask, resolve }",
                "import {carry} from './lily_gifts.mjs';\nimport { ask, resolve }",
            ),
            (
                "    who.curedBefore=site.opener.released;",
                "    who.curedBefore=site.opener.released;carry(who,site.opener.benefit);",
            ),
        ],
    )
    js = out / "support.mjs"
    text = (
        (sim.HERE / "lily_fighter.mjs")
        .read_text()
        .replace("from './lily_", "from '" + sim.HERE.as_uri() + "/lily_")
    )
    js.write_text(text)
    patch(
        js,
        [
            (
                "const row = () => ({",
                "import {support,counters} from './scene/lily_gifts.mjs';\nconst row = () => ({...counters(),",
            ),
            (
                "const mind = book(arm);",
                "const mind = support(arm,base,chosen,engine);",
            ),
            (
                "  g.paid += used.tried;",
                "  g.received+=mind.stats.received;g.expired+=mind.stats.expired;g.paid += used.tried;",
            ),
        ],
    )
    return game, js


def group():
    roster = sim.race.sim.contact.previous.old
    from strength.adventure.captive_report import data

    people = data(roster.PUBLIC / "choices.csv")
    result = [i for i, t in enumerate(people) if t["identity"] in PARTICIPANTS]
    require(len(result) == len(PARTICIPANTS), "check sample")
    return result


def run(people, volume, doses, out, n, reps=16, selected=None, arms=ARMS):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "external paths",
    )
    old = sim.race.sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unknown crew",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "cantrip plan",
    )
    ids = group() if selected is None else selected
    require(
        arms
        and len(set(arms)) == len(arms)
        and set(arms) <= set(ARMS)
        and len(set(ids)) == len(ids)
        and set(ids) <= set(group()),
        "bad selection",
    )
    game, driver = prepare(out)
    jobs = []
    for mode in sim.race.clock.policy.MODES:
        (out / mode).mkdir()
        for i in range(n):
            if ids[i::n]:
                jobs.append(
                    Job(
                        mode + str(i),
                        [
                            "node",
                            str(driver),
                            str(volume),
                            str(people / "party.json"),
                            str(game),
                            str(contract),
                            json.dumps(ids[i::n]),
                            mode,
                            str(reps),
                            str(out / mode / f"{i}.part"),
                            json.dumps(arms),
                        ],
                        timeout=1400,
                    )
                )
    for task in run_jobs(jobs, n):
        require(
            task.exitcode == 0 and not task.error and not task.timed_out,
            task.key + " " + task.stderr.decode()[-920:],
        )
