"""Rebuild the western approach before asking who can respond to a scout."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import lookout_ledger as prior
from . import wing_staff as staff
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

PUBLIC = prior.PUBLIC.with_name("signal-20261216")
STRIDE = 40
MEMBERS = ("Druid", staff.MOON, "Ref", "Wizard", staff.AU)
EDITS = (
    "storm.json",
    "cove_scout.mjs",
    "cove_west.mjs",
    "cove_west_run.mjs",
    "storm.mjs",
    "contest_day.mjs",
    "wing_form.mjs",
    "wing_flight.mjs",
)
NEW = ()
PASS = "Pass without Trace"


def apply(files):
    cfg = json.loads(files["storm.json"])
    ref = "Ref" + staff.SUFFIX
    require(
        ref in cfg["growth"] and ref in cfg["partners"] and ref not in cfg["subjects"],
        "unknown replacement",
    )
    # Retaining the only local source of Invisibility is a pre-declared
    # preparation control. Honor the real book and the single short-rest swap.
    install(
        files,
        "cove_scout.mjs",
        [
            (
                "'coordinate','protect','team'].includes(options.study)",
                "'coordinate','protect','team','rescue'].includes(options.study)",
            ),
            (
                "  if(!choice||",
                "  if(window==='short-rest'&&study==='rescue'&&!survey)choice=['Teleportation Circle','Arcane Eye'];\n  if(!choice||",
            ),
        ],
    )
    cfg["subjects"].append(ref)
    files["storm.json"] = encode(cfg)
    install(
        files,
        "contest_day.mjs",
        [
            (
                "const wingFlight=fieldTrip(h,world,recon,shield);",
                """const wingFlight=h.situation.wing.known&&['Druid','Druid/Circle of the Moon/XPHB','Wizard/Transmuter/AU'].includes(h.member('wizard').identity)?
      fieldTrip(h,world,recon,shield):{adapters:[],active:()=>false,observedMove:()=>{},run:()=>null};""",
            )
        ],
    )
    install(
        files,
        "cove_west.mjs",
        [
            (
                "const W = 'warlock',\n  G = 'rogue',\n  spell = 'Invisibility';",
                "const G='rogue';",
            ),
            (
                "  const cast = () => member(W).actor;",
                """  const W=mode.payer, spell=mode.effect;
  const cast = () => member(W).actor;""",
            ),
            ("'XPHB:Invisibility', {", "'XPHB:'+spell, {"),
            ("        who: W,", "        who:W,spell,"),
            (
                "return !!veil && clock() < veil.until",
                "return spell==='Invisibility' && !!veil && clock() < veil.until",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "member('warlock').actor.con==='Invisibility'",
                "member(veil.who).actor.con==='Invisibility'",
            ),
            (
                "    const floor=p?.cls==='Rogue'",
                """    if(id==='rogue'&&skill==='Stealth'&&at(id)==='cove'){
        const spell=west.report().veil;
        if(spell?.spell==='Pass without Trace'&&at(spell.who)===at(id)&&able(spell.who)&&
          member(spell.who).actor.con===spell.spell&&clock()<spell.until)modifier+=10;
    }
    const floor=p?.cls==='Rogue'""",
            ),
        ],
    )
    install(
        files,
        "wing_form.mjs",
        [
            (
                "    canHide() {",
                """    prior(c){
       assert.ok(!cover&&c.who===W&&c.spell===cloak&&a.con===cloak&&c.until>clock());
       cover={at:c.at,until:c.until,id:c.token};
    },
    canHide() {""",
            )
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "    if (plan.quiet) assert.ok(use('wing-quiet'));",
                """    if(form.wizard&&a.con==='Invisibility'&&first.log.veil?.who===W)world(()=>{a.con=null;});
    if(first.log.veil?.spell==='Pass without Trace'&&a.con==='Pass without Trace'&&first.log.veil.until>clock())form.prior(first.log.veil);
    else if (plan.quiet) assert.ok(use('wing-quiet'));""",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "function cross(s, policy) {",
                "function cross(s,policy,mode) {\n  const W=mode.payer;",
            ),
            (
                "    prepared: bard.actor.prepared.has('Invisibility'),",
                """    prepared: bard.actor.prepared.has(mode.effect),
    payer:W,requested:mode.effect,
    study:r.coveDay.scout.periods,party:team(s),""",
            ),
            ("  if(policy.veil||policy.gift){", "  if(policy.veil&&initial.prepared){"),
            ("bard.actor.con==='Invisibility'", "bard.actor.con===mode.effect"),
            ("  assert.ok(policy.veil);", "  assert.ok(!policy.gift);"),
            (
                "      e.before.warlock.state.slots,\n      e.after.warlock.state.slots,",
                "      e.before[W].state.slots,\n      e.after[W].state.slots,",
            ),
            (
                "for (const { world, policy, label }",
                """function team(s){
   return s.party.actors.map(m=>{
     const a=m.actor;
     return {id:m.id,role:m.identity,selection:m.selection,where:s.session.position(m.id).at,
       hp:a.hp,temp:a.temp,con:a.con||null,speed:a.p.speed,stats:a.p.stat,trained:[...a.p.trained],
       slots:[...a.slots],wild:a.wild,prepared:[...a.prepared]};
   });
}
for (const { world, policy, label }""",
            ),
            (
                "  const result = cross(s, policy);",
                "  const result = cross(s, policy,world.situation.west);",
            ),
        ],
    )
    k = "cove_west_run.mjs"
    code = files[k].decode()
    files[k] = (
        code[: code.index("  const route=first.stop===")]
        + """  const released=team(s);
  const route=first.stop==='returned'&&world.situation.wing.known?structuredClone(s.league.wingFlight.run(s,first)):null;
  const escape=route?.lookout.alarm?s.league.wingFlight.escape(s,route,first):null;
  const final=team(s);
  assert.deepEqual(s.session.assessment().executionFaults,[]);
  console.log(JSON.stringify({seed:world.seed,first,released,route,escape,final}));
}
"""
    ).encode()


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    apply(files)
    return seal(out, files)


def configs():
    for role in MEMBERS:
        yield role, "plain", None
        if role in ("Druid", staff.MOON):
            yield role, "aura", PASS
        if role in ("Wizard", staff.AU):
            yield role, "book", "Invisibility"
            yield role, "keep", "Invisibility"
    yield "Ref", "fixed", "Invisibility"


def template(original, role, name, spell, seed):
    job = deepcopy(original)
    w = job["world"]
    w.update(
        subject=role + staff.SUFFIX,
        partner=("Bard" if name == "fixed" else "Ref") + staff.SUFFIX,
        seed=seed,
    )
    if name == "book":
        w["field"]["study"] = "rescue"
    elif name == "keep":
        w["field"]["study"] = "keep"
    cfg = w["situation"]
    cfg["west"].update(
        veil=bool(spell), payer="warlock" if name == "fixed" else "wizard", effect=spell
    )
    cfg["wing"].update(known=role in staff.GROUP, quiet=False)
    cfg["grasp"]["guard"] = role != staff.AU
    job["policy"]["veil"] = bool(spell)
    return job


def schedule():
    fields = json.loads((prior.PUBLIC / "reach.json").read_bytes())[0]
    for (m, _, native, rows), head in zip(
        prior.watch.schedule(), fields["info"][1], strict=True
    ):
        require(head[0] == m and head[2] == native, "different source")
        q = next(j[-1] for j in rows if j[:3] == ("Druid", "survey", "usual"))
        calls = []
        for first in (316412001, 326412001):
            for seed in range(first, first + 32):
                for role, name, spell in configs():
                    calls.append(
                        (role, name, "direct", template(q, role, name, spell, seed))
                    )
        yield m, head[-2], native, calls


def protocol():
    return {
        "ancestor": sha((prior.PUBLIC / "summary.json").read_bytes()),
        "file": sha((HERE / "signal_crew.py").read_bytes()),
        "configs": list(configs()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule():
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
