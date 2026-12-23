"""Conditional V13 exterior relay. A trace must prove access or the release is unavailable."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import museum_evidence as perception
from . import museum_floor as floor
from . import museum_signal as setup
from . import museum_threshold as threshold
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode


def direct(p, n, alt=False, policy="pull"):
    require(policy in ("pull", "hold", "pause", "caution", "assist"), "unknown posture")
    incoming = dict(stop="", at=p.start, actor=p.roster[p.carrier], jade=False)
    return threshold.cross(
        p,
        n,
        incoming,
        perception.decision(
            perception.Observation(p.start, "guest", True), [], "blocked"
        ),
        retreat="sill",
        alt=alt,
        rush=policy not in ("pause", "caution", "assist"),
        drag=policy != "hold",
        cautious=policy in ("caution", "assist"),
        assist=policy == "assist",
    )


def packet(v, n, profiles, policy="pull"):
    p = floor.party(v, profiles)
    a = direct(p, n, policy=policy)
    return dict(
        policy=policy,
        repeat=n,
        actor=p.carrier,
        stage=v["stamp"],
        at=p.start,
        outcome=a["stop"],
        paid=digest(a),
        hold=a["hold"],
    )


def plans(get, profiles):
    # One witness for each distinct branch and opening. All repetitions
    # remain in the denominator of the independent geometry experiment.
    for q in setup.plans():
        if q["visit"] != "pair":
            continue
        v = get(q)
        for posture in ("pull", "hold"):
            seen = set()
            for n in range(64):
                f = packet(v, n, profiles, posture)
                k = f["outcome"] == "at-open-window", f["hold"]
                if k in seen:
                    continue
                seen.add(k)
                yield q | dict(warrant=f)
                if (
                    k[0]
                    and posture == "pull"
                    and q["seed"] == 29122310
                    and q["team"] == "learned"
                    and q["subject"] == "Ref"
                    and not k[1]
                ):
                    for mode in (
                        "no-window",
                        "no-runner",
                        "leave-on-ground",
                        "no-identity",
                    ):
                        yield q | dict(warrant=f, omit=mode)


def build(root):
    parent = setup.build(root)
    f = opened(parent)
    name = "museum.mjs"
    # A matching pair of conditional actions belongs to the same native clock,
    # participants and custody records. Only rolls already paid upstream may
    # put the actual actor next to a usable window on the following turn.
    change(
        f,
        name,
        [
            ("seed=924,focus,response,", "seed=924,warrant,omit,focus,response,"),
            (
                "  action('break-window',",
                """  let phase=0;
  const matchedRun=o=>warrant&&warrant.outcome==='at-open-window'&&
    o.actorId===warrant.actor&&able(o.actorId);
  action('approach-and-take',6,o=>matchedRun(o)&&!phase&&o.now===warrant.at&&o.visible.at==='bay'&&o.facts.some(routeFact)?[{}]:[],{
    sourceRef:pedestal,resolve:ctx=>{
      if(!onPedestal||pos(egg).at!=='gallery'||at(ctx.actorId)!=='bay'||locked)return no('stone not on stand');
      return {ok:true,apply:true,effects:[transfer(ctx,ctx.actorId,'gallery'),custody(egg,'gallery',null,ctx.actorId)],
        information:[{sourceRef:pedestal,origin:'southern passage',method:'snatch',paid:warrant.paid}]};
    },apply(){phase=1;onPedestal=false;locked=true;alarm=true;watchRules.noise('gallery','pedestal');}});
  action('break-and-release',6,o=>matchedRun(o)&&phase===1&&o.now===warrant.at+6&&o.visible.at==='gallery'&&
      o.visible.pane==='intact'&&o.visible.holding&&omit!=='no-window'?[{}]:[],{
    sourceRef:CARD,resolve:ctx=>{
      if(windowBroken||pos(egg).holder!==ctx.actorId||!locked)return no('bad release');
      return {ok:true,apply:true,effects:[custody(egg,'gallery',ctx.actorId,null),{
        kind:'transfer',mode:'movement',edgeId:edge('gallery','street'),ids:[egg],from:'gallery',to:'street',capacity:1,loads:[{id:egg,units:1}]}],
        information:[{sourceRef:book+'018',from:'gallery',to:'street',feet:30,origin:'card-only pane'}]};
    },apply(){phase=2;windowBroken=true;watchRules.noise('gallery','window');}});
  action('break-window',""",
            ),
            ("    return {card:'1C',purpose:", "    return {phase,card:'1C',purpose:"),
        ],
    )
    # This short slice has no evidence for the subsequent detention. Keep the
    # indoor contact as an explicit unresolved branch, never score a safe exit.
    change(
        f,
        "museum_watch.mjs",
        [
            (
                "    if(mode==='combat')stop(",
                """    if(mode==='combat'&&at(g)==='gallery'){
      sight.push([clock(),'interior-pending',g,target,at(g)]);return;
    }
    if(mode==='combat')stop(""",
            )
        ],
    )
    return seal(root / "museum-code", f)


def driver():
    s = setup.script()
    lo = s.index("  if(x.visit!=='witness')return finish('before V9')")
    hi = s.index("\n}", lo)
    s = (
        s[:lo]
        + """  route.courier=ids.find(i=>local(i).at==='street')??null;
  if(!take(p,carrier,'approach-and-take'))return finish('no opening');
  if(!take(p,carrier,'break-and-release'))return finish('no release');
  const runner=route.courier;
  if(!runner||x.omit==='leave-on-ground')return finish('unclaimed');
  assert.ok(local(runner).looseEgg&&take(p,runner,'recover-egg'));
  if(x.omit==='no-identity'){
    for(const point of ['alley','quill-entry','quill-room'])assert.ok(move(runner,point));
    assert.ok(!take(p,runner,'receipt'));
    return finish('no confirmed person');
  }
  receive(p,runner);
  return finish('look for receiver');"""
        + s[hi:]
    )
    # In the no-runner control the observers go on to the alley before
    # closing. No silent collection by someone who did not wait at the drop.
    s = s.replace(
        "  for(const id of ids)if(local(id).at!=='street')assert.ok(move(id,'bay'));",
        """  for(const id of ids)if(local(id).at!=='street')assert.ok(move(id,'bay'));
  if(x.omit==='no-runner'){
    for(const i of ids)if(local(i).at==='street')assert.ok(move(i,'alley'));
  }""",
    ).replace("if(local(id).at!=='street')p.start", "if(local(id).at==='bay')p.start")
    return s.replace(
        " const info={q,team,",
        """ const hand=r.events.filter(e=>e.type==='completion'&&e.at>7506).map(e=>[e.at,e.actorId,e.adapterId,e.changes?.filter(u=>u.id===r.object.id||u.id===e.actorId)?.map(u=>[u.id,u.at,u.holder])]);
 const info={q,phase:r.phase,hand,reception:r.watch.reception,box:r.watch.crystal,recipient:r.recipient,team,""",
    )


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    code = build(root)
    path = root / "sill.mjs"
    s = driver()
    if not path.exists():
        path.write_text(s)
    require(path.read_text() == s, "controller")
    out = root / "sill"
    out.mkdir(exist_ok=True)
    profiles = floor.profiles(root)

    def get(q):
        v = json.loads((root / "foyer" / (digest(q) + ".json")).read_bytes())
        require(
            v["q"] == q
            and v["edition"] == setup.PARENT
            and v["driver"] == digest(setup.script()),
            "wrong stage",
        )
        return v

    jobs = []
    qs = list(plans(get, profiles))
    print(code.name, len(qs), flush=True)
    for i in range(0, len(qs), 5):
        jobs.append(
            Job(
                str(i),
                ["node", str(path), str(code), json.dumps(qs[i : i + 5])],
                timeout=160,
            )
        )
    for r in run_jobs(jobs, n):
        require(
            not (r.error or r.exitcode or r.timed_out or r.stdout_truncated),
            str(r.stderr[:800]),
        )
        group = [json.loads(t) for t in r.stdout.splitlines()]
        require(
            [v["q"] for v in group] == qs[int(r.key) : int(r.key) + 5], "misaligned"
        )
        for v in group:
            file = out / (digest(v["q"]) + ".json")
            blob = encode(v | dict(edition=code.name, driver=digest(s)))
            if file.exists():
                require(file.read_bytes() == blob, "drift")
            else:
                file.write_bytes(blob)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
