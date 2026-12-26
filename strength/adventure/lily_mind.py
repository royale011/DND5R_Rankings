"""Recheck the bottleneck: one paid attempt, more time or a real Fighter expenditure."""

import json
from pathlib import Path

from strength.adventure import lily_race as race
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
ARMS = ("old", "door", "earlier", "mind", "open3", "together", "reserve", "open10")
NEW = ["delegate", "team", "team3", "team10", "last", "keep"]
ALL = ARMS + tuple(NEW)
PHASES = ("intro", "search", "trust", "help", "door")


def prepare(out):
    hook, _ = race.prepare(out)
    room = hook.parent
    patch = race.sim.patch
    (room / "lily_mind.mjs").write_bytes((HERE / "lily_mind.mjs").read_bytes())
    patch(
        hook,
        [
            (
                "import {incoming,focus}",
                "import {settle} from './lily_mind.mjs';\nimport {incoming,focus}",
            ),
            (
                "  const tries = conditions.tries ?? 1;",
                "  c.mind=conditions.mind;const tries = conditions.mind.attempts;",
            ),
            (
                "  if (!gear || !keys)",
                "  for(const a of c.actors) assert.equal(a.max.wind,a.stock.wind);\n  if (!gear || !keys)",
            ),
            (
                "    opened = roll + (value ?? who.card.skill[index]) >= 15;",
                "    opened = c.mind.test(c,who,'door',roll + (value ?? who.card.skill[index]),15) >= 15;",
            ),
            (
                "  if(opening)apply(day,opening);",
                "  if(opening){settle(day,opening);apply(day,opening)}",
            ),
        ],
    )
    patch(
        room / "lily_visit.mjs",
        [
            (
                "  const n = d20(who, party, a, 'speak-' + witness, 8, 'Persuasion');",
                """  assert.equal(witness,'Ilmar')
  const n=who.mind.test(who,a,'intro',d20(who,party,a,'speak-'+witness,8,'Persuasion'),dc);""",
            )
        ],
    )
    patch(
        room / "lily_belief.mjs",
        [
            (
                "const value = Math.max(d, help ? session.roll('T6-help', guide, 20) : 0) + guide.card.skill[3];",
                "const value=session.mind.test(session,guide,'search',Math.max(d,help ? session.roll('T6-help',guide,20):0)+guide.card.skill[3],15);",
            ),
            (
                "const total = (who.card.silver ? Math.max(die, 10) : die) + who.card.skill[8];",
                "const total=session.mind.test(session,who,'trust',(who.card.silver?Math.max(die,10):die)+who.card.skill[8],17);",
            ),
            (
                "const total = (who.card.silver ? Math.max(10, die) : die) + who.card.skill[index];",
                "const total=c.mind.test(c,who,'help',(who.card.silver?Math.max(10,die):die)+who.card.skill[index],15);",
            ),
        ],
    )
    patch(
        room / "lily_first.mjs",
        [
            (
                "    snapshot: party.snapshot(),",
                "    prepaid:party.actors.map(a=>a.max.wind-a.stock.wind),snapshot:party.snapshot(),",
            )
        ],
    )
    patch(
        room / "lily_panel.mjs",
        [
            (
                "mayInfer: false, investigated: true",
                "mayInfer: site.infer===true, investigated: true",
            )
        ],
    )
    patch(
        hook,
        [
            ("quietOnly = false } = {})", "quietOnly = false,mind } = {})"),
            (
                "const score = (o) => (o.value",
                "const score = (o) => mind.extra(o.who,'door')+(o.value",
            ),
        ],
    )
    patch(
        room / "lily_visit.mjs",
        [
            (
                "b.card.skill[8] + (b.card.silver ? 2.25 : 0) - a.card.skill[8]",
                "who.mind.extra(b,'intro')-who.mind.extra(a,'intro')+b.card.skill[8] + (b.card.silver ? 2.25 : 0) - a.card.skill[8]",
            )
        ],
    )
    patch(
        room / "lily_belief.mjs",
        [
            (
                "const score = (a) => a.card.skill[index]",
                "const score = (a) => c.mind.extra(a,'help')+a.card.skill[index]",
            ),
            (
                "b.card.skill[3] - a.card.skill[3]",
                "session.mind.extra(b,'search')-session.mind.extra(a,'search')+b.card.skill[3] - a.card.skill[3]",
            ),
            (
                "b.card.skill[8] + (b.card.silver ? 2.25 : 0) - (a.card.skill[8]",
                "session.mind.extra(b,'trust')-session.mind.extra(a,'trust')+b.card.skill[8] + (b.card.silver ? 2.25 : 0) - (a.card.skill[8]",
            ),
        ],
    )
    return hook


def run(people, volume, doses, out, n, ids, reps=16, arms=ARMS):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "external work",
    )
    require(
        arms
        and len(set(arms)) == len(arms)
        and set(arms) <= set(ALL)
        and len(set(ids)) == len(ids)
        and all(type(i) is int and 0 <= i < 570 for i in ids),
        "wrong cases",
    )
    old = race.sim.contact.previous.old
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
        "changed spells",
    )
    game = prepare(out)
    jobs = []
    for mode in race.clock.policy.MODES:
        (out / mode).mkdir()
        for i in range(n):
            if ids[i::n]:
                jobs.append(
                    Job(
                        mode + str(i),
                        [
                            "node",
                            str(HERE / "lily_fighter.mjs"),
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
            task.key + " " + task.stderr.decode()[-716:],
        )
