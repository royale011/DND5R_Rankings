"""Inject a paired two-person timing comparison into the existing five-level room trial.
Keep earlier clocks runnable. Never modify an original source file or a roster.
"""

import json
import sys
from pathlib import Path

from strength.adventure import lily_intercept as sim
from strength.adventure import lily_paths as clock
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
BOTH = ("after", "near", "close", "normal", "first", "far", "further")
FOCUS = (
    "after",
    "normal",
    "first",
    "kitchen",
    "sentry",
    "hold",
    "holdEarly",
    "earlierKitchen",
    "earlierSentry",
    "earlierHold",
)
EXTRA = ("lag", "absent", "arrived", "sprint", "atSecond", "atThird")


def prepare(work):
    main = sim.hook(work)
    scene = main.parent
    for key in ("lily_delay", "lily_relay", "grid_geometry"):
        f = key + ".mjs"
        (scene / f).write_bytes((HERE / f).read_bytes())
    sim.patch(
        main,
        [
            (
                "import {advance,apply}",
                "import {incoming,focus} from './lily_delay.mjs';\nimport {advance,apply}",
            ),
            (
                "  c.spend(18);",
                "  c.spend(conditions.early?.waves && !conditions.early.waves.all ? 6 : 18);",
            ),
            (
                "  const q = battle(day, foes, {\n    reach: 20,",
                """  const lapse=opening?.waves
  const order=lapse?.target?focus(lapse.target,k=>face(seed,1000000,'visible-foe',k)):undefined
  const wave=lapse&&!lapse.all?incoming(foes,lapse.mode,lapse.clearance):undefined
  const q = battle(day, foes, {
    ...(wave?{onTurn:()=>false,finished:()=>wave.end()}:{}),
    operate:order?((d,i,r,alive)=>order.choose(alive,r)):undefined,
    reach: lapse?.clearance??20,""",
            ),
            (
                "    phase(day, i) {",
                "    phase(day, i, turn) {\n      wave?.phase(i,turn)",
            ),
            (
                "    enemyAction(d, e, r) {",
                "    enemyAction(d, e, r) {\n      if(wave?.move(e,r))return true",
            ),
            (
                "  const local = q.won;",
                """  frame.timing=wave?.receipt()
  if(frame.timing?.absent)q.won=false
  const local=q.won;""",
            ),
            ("    rounds: q.turns,", "    timing: frame.timing, rounds:q.turns,"),
        ],
    )
    # Both lead and follower spend round one moving. In round two the lead
    # identifies and clears a side square. The follower has one unaided action.
    sim.patch(
        scene / "lily_first.mjs",
        [
            (
                "  party.spend(move);\n  party.spend(6);",
                """  if(opts.waves?.all){assert.equal(actions,0)}else if(opts.waves){
    assert.ok(!opts.audible&&actions<=1&&party.actors.length===4);
    if(!actions)party.spend(6)
  }else {party.spend(move);party.spend(6)}""",
            ),
            (
                "  party.note('study-T17');",
                "  if(!opts.waves?.all)party.note('study-T17');",
            ),
            (
                "martial: checkMind, early: source",
                "martial: checkMind, early: source, alone: !!opts.waves",
            ),
            (
                "  const cutoff = intro.at + move + 6 + 6 * actions;",
                "  const cutoff = opts.waves?.all?intro.at:opts.waves ? intro.at+6 : intro.at+move+6+6*actions;",
            ),
            ("    clock: party.now,", "    waves:opts.waves,clock:party.now,"),
        ],
    )
    sim.patch(
        scene / "lily_visit.mjs",
        [
            (
                "martial = false, early = undefined",
                "martial = false, early = undefined, alone = false",
            ),
            (
                "early?crew.filter(b=>b!==early):crew",
                "alone?[a]:early?crew.filter(b=>b!==early):crew",
            ),
        ],
    )
    # Write a separate driver outside the historical timing panel.
    driver = work / "report.mjs"
    text = (sim.HERE / "lily_intercept.mjs").read_text()
    text = text.replace("from './lily_", "from '" + sim.HERE.as_uri() + "/lily_")
    driver.write_text(text)
    sim.patch(
        driver,
        [
            (
                "  after: null,",
                """  after: null,
  ...Object.fromEntries(['kitchen','sentry','hold','holdEarly','earlierKitchen','earlierSentry','earlierHold'].map(key=>[key,{
    actions:Number(key==='holdEarly'),move:6,checkMind:true,route,waves:{mode:process.argv.at(-1),clearance:20,all:key.startsWith('earlier'),
    target:key.replace('earlier','').replace('Early','').toLowerCase()}
  }])),
  ...Object.fromEntries(['near','close','normal','first','far','further'].map((key,i)=>[key,{
    actions:i%2,move:6,checkMind:true,route,waves:{mode:process.argv.at(-1),clearance:15+5*Math.floor(i/2)}
  }])),""",
            ),
            (
                "  if (!v.entered) return v;",
                """  if (!v.entered) return v;
  if(opt.early?.waves && !opt.early.waves.all){
    const z=result.timing
    assert.ok(z&&opener&&!opener.tries.some(t=>t.aid||t.guided))
    assert.ok(base.every(c=>engine.actors[c.proof].speed>=30))
    assert.equal(opener.clock,opener.log.find(t=>t[1]==='study-T17')[0]+6*opt.early.actions)
    Object.assign(v,{lag:z.lag,absent:z.absent,arrived:z.entered,sprint:z.hagRush,
     atSecond:Number(z.entered===2),atThird:Number(z.entered===3)})
    assert.ok(!z.guardRush)
  }""",
            ),
            (
                "    moreDeaths: 0,",
                "    lag:0,absent:0,arrived:0,sprint:0,atSecond:0,atThird:0,moreDeaths: 0,",
            ),
            (
                "  q.n++;",
                "  q.n++;for(const f of ['lag','absent','arrived','sprint','atSecond','atThird'])q[f]+=v[f]??0;",
            ),
        ],
    )
    return main, driver


FOLLOW = ("after", "normal", "kitchen", "sentry", "hold", "holdEarly")
ADDONS = (
    "clear",
    "clearLost",
    "clearEqual",
    "clearFour",
    "clearTries",
    "strictLost",
    "strictEqual",
    "escapedClear",
    "holdWait",
)


def follow(script):
    sim.patch(
        script,
        [
            (
                "  assert.ok(v.done >= pre",
                """  // A separate branch with the SAME postcombat balances, before
  // different time budgets are selected. Never continue a truncated
  // five-minute trace by overwriting the costs it already paid.
  let paid=v.done, stage=v.stage;
  if(!result.started && result.local && result.departed){
    assert.ok(state&&state.site.now===state.postAt+result.wait+726)
    const extra=quiet.encounter(chosen,state.hand,{...state.site,identified,opener},seed,'later',true)
    assert.ok(extra.day.rescued>=pre&&extra.day.rescued<=3+q.recognized)
    paid=extra.day.rescued;stage='safe'
    v.escapedClear=1;v.holdWait=result.wait
    v.clearTries=extra.beforeLong?.used.tried??extra.spent.tried
  }else v.clearTries=v.effort
  v.clear=Number(stage==='safe')
  v.clearFour=Number(stage==='safe'&&paid===4);
  [v.clearLost,v.clearEqual]=score(stage,paid);
  [v.strictLost,v.strictEqual]=result.departed?score('pending',pre):score(v.stage,v.done)
  assert.ok(v.done >= pre""",
            ),
            (
                "    more: 0,",
                "    clear:0,clearLost:0,clearEqual:0,clearFour:0,clearTries:0,strictLost:0,strictEqual:0,escapedClear:0,holdWait:0,more:0,",
            ),
            (
                "  q[v.stage]++;",
                "  for(const k of ['clear','clearLost','clearEqual','clearFour','clearTries','strictLost','strictEqual','escapedClear','holdWait'])q[k]+=v[k]??0;\n  q[v.stage]++;",
            ),
        ],
    )


def run(
    people,
    volume,
    doses,
    out,
    n,
    rep=16,
    selected=None,
    *,
    focus=False,
    confirmation=False,
):
    require(
        type(n) is int
        and 1 <= n <= 16
        and rep in (1, 16)
        and not out.exists()
        and not any(
            x.resolve().is_relative_to(ROOT.resolve())
            for x in (people, volume, doses, out)
        ),
        "external work required",
    )
    clock.verify()
    old = sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unverified roster",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed cantrips",
    )
    ids = sim.contact.previous.seats() if selected is None else selected
    game, script = prepare(out)
    if confirmation:
        follow(script)
    jobs = []
    for mode in clock.policy.MODES:
        (out / mode).mkdir()
        for i in range(n):
            if ids[i::n]:
                jobs.append(
                    Job(
                        mode + str(i),
                        [
                            "node",
                            str(script),
                            str(volume),
                            str(people / "party.json"),
                            str(game),
                            str(contract),
                            str(out / mode / f"{i}.part"),
                            json.dumps(ids[i::n]),
                            str(rep),
                            json.dumps(
                                FOLLOW if confirmation else FOCUS if focus else BOTH
                            ),
                            mode,
                        ],
                        timeout=1600,
                    )
                )
    for task in run_jobs(jobs, n):
        require(
            task.exitcode == 0 and not task.error and not task.timed_out,
            task.key + " " + task.stderr.decode()[-882:],
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), int(sys.argv[5]))
