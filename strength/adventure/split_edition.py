"""Run new field actions in sealed children of the original 2D sessions."""

import json

from . import contest_report as parent
from . import contest_trials as trials
from . import reach_edition
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .grid_policy import MODES
from .harbor_trials import clone
from .live_pilot import HERE, ROOT
from .validation import digest

FILES = ("split_rally.mjs", "split_return.mjs", "split_options.mjs")


def program(src, work, mode, control=False, wait=True):
    require(
        mode in MODES
        and not work.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(src.resolve()),
        "isolated edition required",
    )
    work.mkdir(exist_ok=True, parents=True)
    index = json.loads((parent.PUBLIC / "inputs.json").read_bytes())
    base = next(
        g
        for g in index["base"]["groups"]
        if g["parent"]
        == trials.edition.get(trials.REF if control else trials.WIZARD, mode)["edition"]
    )
    if control:
        packet = next(
            g
            for g in index["substitute"]["groups"]
            if g["mode"] == mode and g["watch"] == wait
        )
        path = src / "reference"
    elif wait:
        packet = next(g for g in index["late"]["groups"] if g["mode"] == mode)
        path = src / "extra"
    else:
        packet = base
        path = src / "release"
    source = packet["edition"]
    require(digest(packet["manifest"]) == source, "wrong parent")
    clone(src / "release", work, base["native"])
    body = reach_edition.load(path / source)
    require(
        body["contest_rounds.mjs"] == (HERE / "contest_rounds.mjs").read_bytes(),
        "rebuild the corrected area filter",
    )
    for name in FILES:
        body[name] = (HERE / name).read_bytes()
    bind(body)
    return seal(work, body), source, base["native"]


def bind(f):
    install(
        f,
        "contest_day.mjs",
        [
            (
                "import { care }",
                "import {bindRally} from './split_rally.mjs';\nimport { care }",
            ),
            (
                "const reach = day.reach;",
                "const rally=bindRally(h,()=>party);\n  const reach = day.reach;",
            ),
            (
                "b.leave([id, depart(id)]);",
                "b.leave([id, depart(id)]);rally.arrived(s,[id,depart(id)]);",
            ),
            ("      b.next(k + 1);", "      b.next(k + 1);rally.dispatch(s);"),
            ("    report,\n    proceed,", "    report, rally,\n    proceed,"),
        ],
    )
    install(
        f,
        "storm_cove_policy.mjs",
        [
            (
                "s.league.proceed(s);",
                "s.league.proceed(s);\n    if(s.league.rally.settle(s))return end();",
            )
        ],
    )
    # The unknown combat outcome remains in coverage and in its own score.
    # Only a proved complete handoff can remove its veto from the vane.
    install(
        f,
        "storm.mjs",
        [
            (
                "    const gearCp=original+",
                """    const delivered=league.rally.delivered()&&localScore.parts[1].value===true;
    const taskGaps=delivered?coverageGaps.filter(g=>!(g.part==='vane'&&g.reason.startsWith('B13: '))):coverageGaps;
    const gearCp=original+""",
            ),
            (
                "cardAssessment:evaluateObjectives(session,cardContracts['2D'],{missing:coverageGaps})",
                "cardAssessment:evaluateObjectives(session,cardContracts['2D'],{missing:taskGaps})",
            ),
            (
                "pressure:evaluateObjectives(session,pressure,{missing:coverageGaps})",
                "pressure:evaluateObjectives(session,pressure,{missing:taskGaps})",
            ),
        ],
    )
    install(
        f,
        "contest_observer.mjs",
        [
            (
                "    mode: rule.mode,",
                "    mode: rule.mode, rally:game.league.rally.report(),",
            )
        ],
    )
    install(
        f,
        "storm.mjs",
        [
            (
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect",
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,load,strength,clean",
            )
        ],
    )
    install(
        f,
        "contest_day.mjs",
        [
            (
                "import {bindRally}",
                "import {bindReturn} from './split_return.mjs';\nimport {bindRally}",
            ),
            (
                "const reach = day.reach;",
                """const relief=bindReturn(h,rally,{step,current:()=>battle,charges,instruct,acting:id=>{acting=id;},
       detach:(id,foe)=>apply(battle,battle.by(id),{name:'detach',target:foe})});
    const reach=day.reach;""",
            ),
            ("report, rally,", "report,rally,relief,"),
            ("adapters: [succession,", "adapters: [...relief.adapters,succession,"),
            (
                "if (u.escaped || (!u.pc && !u.hp)) continue;",
                """const inbound=u.pc&&u.escaped&&relief.start(s,u);
        if (u.escaped&&!inbound || (!u.pc && !u.hp)) continue;""",
            ),
            (
                "if (u.pc && u.hp) player(s, u);",
                """if (u.pc && u.hp && (inbound||relief.has(u.id)))relief.play(s,u,inbound);
        else if (u.pc && u.hp) player(s, u);""",
            ),
            (
                "if (!b.alive().length && b.present().length",
                "if (!relief.waiting()&&!b.alive().length && b.present().length",
            ),
            (
                "if (acted && !channelFree(id, 'main')",
                """const meet=v.attempts.find(d=>d.adapterId==='split-accept');
      if(meet)return meet;
      if (acted && !channelFree(id, 'main')""",
            ),
        ],
    )
    install(
        f,
        "harbor_check.mjs",
        [
            (
                "if(e.adapterId==='recover-cargo'){",
                """if(e.adapterId==='split-transfer'){
           assert.ok(hold===e.declaration.from&&e.actorId===c.holder&&c.at==='B13-entry'&&e.before[hold].state.hp===0);
         }else if(e.adapterId==='recover-cargo'){""",
            )
        ],
    )
    install(
        f,
        "contest_observer.mjs",
        [
            (
                "rally:game.league.rally.report(),",
                """rally:game.league.rally.report(), relief:game.league.relief.report(),
        outside:events.filter(e=>e.type==='completion'&&e.adapterId.startsWith('split-')).map(e=>[
         e.at,e.actorId,e.adapterId,e.actionId,e.changes.map(c=>[c.id,c.from,c.at,c.oldHolder,c.holder])]),
        road:end.filter(e=>e.adapterId==='journey'&&e.declaration.to==='square'&&e.changes.some(c=>c.from==='cove')).map(e=>[e.actorId,e.startedAt,e.at,e.actionId]),
        """,
            )
        ],
    )
