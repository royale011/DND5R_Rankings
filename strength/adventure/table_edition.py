"""Conditional 4D. Restrict the planner to a local offer, not a scored record."""

from . import aftermath_edition as edition
from . import passage_evidence as bank
from . import passage_matched as matched
from . import passage_trials as base
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE


def actor(folder, *, separate=True):
    body = edition.files(folder)
    # Make legal lifting available independently of the old plan's preferred
    # ordering. The hand, capacity, place and active-load checks still apply.
    install(
        body,
        "aftermath_shop.mjs",
        [
            (
                "(plan === 'carry' || (['rescue', 'mass'].includes(plan) && !weight.drag) || tried(id, t)) &&",
                "",
            ),
            (
                ".filter((t) => select(o.actorId, t))\n        .map((target) => ({ target }));",
                ".filter((t) => select(o.actorId, t))\n        .map((target) => ({ target, ...(key==='aid-lift' ? {drag:load(o.actorId,target).drag} : {}) }));",
            ),
        ],
    )
    if separate:
        edition.add(body, "draw_jobs.mjs", "")
        body["workshop.mjs"] = (
            b"import {jobs as checksFor} from './draw_jobs.mjs';\n"
            + body["workshop.mjs"]
        )
        install(
            body,
            "workshop.mjs",
            [
                (
                    "const dice=new Dice(seed),checks=",
                    "const taskDie=checksFor('4D',seed),dice=new Dice(seed),checks=",
                ),
                (
                    "const face=dice.die(20),modifier=member(ctx.actorId).actor.p.prime",
                    """const face=taskDie('dispel',String(clock()-entryAt),ctx.actorId,ctx.attempt.target)(20),modifier=member(ctx.actorId).actor.p.prime""",
                ),
            ],
        )
    return edition.seal(folder.parent, body)


def scripts():
    src, tail = base.trials.SCRIPT.read_text().split("for (const { where, ...q }")
    require("writeFileSync" in tail, "changed workshop")
    begin = src.index("    const choice =")
    end = src.index("    const here =", begin)
    src = src[:begin] + """    function aid(){
      const menu = options().filter(o=>o.adapterId.startsWith('help-')||['aid-lift','aid-check'].includes(o.adapterId));
      const simplified=menu.map(o=>({action:o.adapterId,patient:o.target,rank:o.rank??0,drag:!!o.drag}));
      const chosen=assist(prior,simplified);
      if(chosen) assert.ok(spend(menu[simplified.indexOf(chosen)]));
    }
    aid();
""" + src[end:]
    changes = [
        (
            "import { route, stoppedHere, orders as protocols } from './exit_orders.mjs';",
            "import {stoppedHere} from './exit_orders.mjs';\nimport {assist,act,agreement,leaveAfter} from './table_policy.mjs';",
        ),
        ("function run(q, order)", "function run(q, prior, checkOnly=null)"),
        (
            "const decision = route(order, t.round, id, here.room, pillars, !!carry, !!spell);",
            """const decision=act(prior,{round:t.round,room:here.room,carrying:!!carry,
      humming:!!target,quiet:!!stoppedHere(here),work:!!spell,vessel:!!find('dagger-body')});""",
        ),
        (
            "case 'work':\n        attempt();\n        break;",
            """case 'wait': break;
      case 'work': {
        const stopped=attempt();
        const withdraw=leaveAfter(prior,t.round,stopped);
        // Referee intervention starts *after* the action, only at a registered
        // observation. Decisions and payments up to this point are identical.
        const fork=checkOnly&&proof.post.checksum===checkOnly;
        if(fork?!withdraw:withdraw)move();
        break;
      }""",
        ),
        ("aid(choice.filter((name) => name !== 'aid-lift'));", "aid();"),
    ]
    for old, new in changes:
        require(src.count(old) == 1, "changed offer")
        src = src.replace(old, new)
    return {
        "table_policy.mjs": (HERE / "table_policy.mjs").read_bytes(),
        "exit_orders.mjs": (HERE / "exit_orders.mjs").read_bytes(),
        "table.mjs": (src + """
for(const {where,briefings,...q} of JSON.parse(jobs)) {
  const primaries=briefings.map(agreement).map(prior=>run(q,prior));
  const results=primaries.map((main,i)=>{
    const points=main.points.filter(p=>p.mask==='111'&&p.post);
    const point=points.find(p=>p.post.stopped)??points.find(p=>p.t===3);
    const alternative=point?run(q,agreement(briefings[i]),point.post.checksum):null;
    return {main,alternative};
  });
  writeFileSync(where,gzipSync(JSON.stringify({input:q,result:results,edition:folder.split('/').at(-1),rankEligible:false})),{flag:'wx'});
}
""").encode(),
    }


def build(root, *, separate=True):
    result = {}
    for (p, c), d in base.trials.materialize(root).items():
        if p != "mass":
            continue
        prep = matched.build(base.child.apply(d), "with")
        require(
            prep.name == bank.version({"plan": p, "control": c}, "with"), "wrong role"
        )
        result[c] = actor(prep, separate=separate)
    return result
