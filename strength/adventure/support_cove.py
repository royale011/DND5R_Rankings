"""2D: issue a Bardic Inspiration at a real shared stop. Preserve the fire, rest and route."""

import json
from copy import deepcopy

from . import treasury_trail as trail
from . import treasury_transport as transport
from . import treasury_trials as trials
from .chain_catalog import require
from .cove_eye_edition import install
from .live_pilot import ROOT
from .validation import digest, encode, verify_bundle

CASES = ("none", "square", "tight", "separate", "extra", "rested", "mile", "shore")
SCRIPT = "cove_west_run.mjs"


def bind(source, work, uid, native):
    parent = trail.lower.build(source, work, uid, native)
    f = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    trail.split(f)
    install(
        f,
        "cove_inspire.mjs",
        [
            (
                "at(bard) === 'last-mile' &&",
                "['square','rest-stop','last-mile','cove'].includes(at(bard)) &&",
            ),
            ("at(recipient) === 'last-mile'", "at(recipient) === at(bard)"),
            (
                "assert.ok(gift && !pending && giver.inspire === gift.after);",
                "assert.ok(gift && !pending);",
            ),
        ],
    )
    install(
        f,
        "storm_cove_policy.mjs",
        [
            ("playCove(s,{detour,", "playCove(s,{support=null,detour,"),
            (
                "    if(!travel('rest-stop'))",
                "    if(support)support('square');\n    if(!travel('rest-stop'))",
            ),
            (
                "  if(rest&&ids.every",
                "  if(support)support('before');\n  if(rest&&ids.every",
            ),
            (
                "  if(!travel('last-mile'))",
                "  if(support)support('rested');\n  if(!travel('last-mile'))",
            ),
        ],
    )
    install(
        f,
        "storm.mjs",
        [
            (
                "function restAll(){\n    const qs=pcIds.map",
                """function restAll(omit=null){
    const qs=pcIds.filter(id=>id!==omit).map""",
            )
        ],
    )
    install(
        f,
        "storm_cove_policy.mjs",
        [
            ("support=null,detour,", "support=null,stagger=false,detour,"),
            (
                "if(rest&&ids.every(id=>find(s.view(id),'short-rest')))s.restAll();",
                """if(rest&&stagger)s.restAll('warlock');
  else if(rest&&ids.every(id=>find(s.view(id),'short-rest')))s.restAll();""",
            ),
        ],
    )
    raw = f[SCRIPT].decode()
    before = raw.index("  if(policy.veil||policy.gift)")
    after = raw.index("  for (let n = 0; n < 120", before)
    # Do not bypass source availability, in-person sight/hearing,
    # the original scene turn API or the once-per-rest resource.
    install(
        f,
        SCRIPT,
        [
            (
                raw[before:after],
                """  support('mile');
  const party=['wizard','cleric','warlock','rogue'];
  s.journey(party,'cove');
  assert.ok(party.every(id=>at(id)==='cove'));
  support('shore');
  const checkIn={at:s.session.now,con:bard.actor.con,slots:[...bard.actor.slots],uses:bard.actor.inspire};
""",
            ),
            (
                "  const r = playCove(s, { ...policy, finish: false });",
                """  const window=[], choice=policy.giveAt;
  const support=place=>{
    const actor=s.party.actors.find(m=>m.id===W).actor;
    const t=s.session.now, where=at(W), patient=at(G);
    const record={place,t,where,patient,uses:actor.inspire,paid:false};
    if(choice===place){
      assert.equal(where,patient);
      let offered=false;
      s.sceneTurn(W,v=>{
        if(offered)return null;
        const d=call(v,'west-inspire');assert.ok(d);
        offered=true;return d;
      });
      assert.ok(offered && s.session.now===t);
      if(!policy.stagger)s.session.advanceTo(t+6);
      record.paid=true;
    }
    record.committed=t+(record.paid?6:0);record.until=s.session.now;record.left=actor.inspire;
    window.push(record);
  };
  const r = playCove(s, { ...policy, support,finish: false });""",
            ),
            (
                "    visit:s.west.visit(),initial,checkIn,",
                """    visit:s.west.visit(),initial,checkIn,window,rested:r.restReceipts.filter(e=>e.kind==='short-rest').map(e=>[e.actorId,e.at]),""",
            ),
            ("debits:events.filter(", "debits:s.session.audit().filter("),
        ],
    )
    return trail.lower.edition.seal(work, f)


def schedule(small=False):
    for m, ref, uid, native, rows in trials.schedule():
        jobs = []
        for base in rows:
            if base["policy"]["veil"] or not base["policy"]["gift"]:
                continue
            for case in CASES:
                q = trials.declare(deepcopy(base), "walk")
                q["label"] = case
                q["policy"]["giveAt"] = (
                    "before" if case in ("tight", "separate", "extra") else case
                )
                q["policy"]["stagger"] = case == "separate"
                q["world"]["safeSeconds"] = 3606 if case == "extra" else 3600
                if case == "none":
                    q["policy"]["gift"] = None
                    q["world"]["situation"]["west"]["gift"] = None
                jobs.append(q)
            if small:
                break
        yield m, ref, uid, native, jobs


def run(source, root, workers, small=False):
    require(
        1 <= workers <= 16
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not root.resolve().is_relative_to(source.resolve()),
        "external work only",
    )
    out = root / "cove"
    out.mkdir(parents=True, exist_ok=True)
    for m, ref, uid, native, qs in schedule(small):
        p = bind(source, out, uid, native)
        for at in range(0, len(qs), 64):
            block = qs[at : at + 64]
            dst = out / (p.name + "-" + digest(block) + ".json")
            if dst.exists():
                cached = json.loads(dst.read_bytes())
                require(
                    cached[0] == digest(block)
                    and cached[1] == digest(cached[2])
                    and len(cached[2]) == len(block),
                    "stale cove packet",
                )
                continue
            results = transport.jobs(p, block, workers)
            with dst.open("xb") as h:
                h.write(encode([digest(block), digest(results), results]))
            print(m, ref, at + len(block), p.name, flush=True)
