"""F2. Commit to a fallback role before the dragon offers any crystals."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import grid_policy as grid
from . import rescue_watch as parent
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

native = parent.trial.build.earlier.native
DUTIES = ("fixed", "relief", "nearest", "walls")
# All three earlier panels, including the unselected portion of the legacy
# sample. A new panel is held apart from those used to choose the policy.
CONFIRM = (93230801, 96012101)
PANELS = {
    "guard": tuple(start for _, start in parent.trial.PANELS),
    "fresh": tuple(start for _, start in parent.repeat.PANELS),
    "legacy": tuple(start for _, start in parent.earlier.PANELS),
    "confirm": CONFIRM,
}


def schedule():
    seeds = set()
    for tag, starts in PANELS.items():
        for start in starts:
            for seed in range(start, start + 64):
                require(seed not in seeds, "duplicate encounter")
                seeds.add(seed)
                for mode, control, duty in product(grid.MODES, (False, True), DUTIES):
                    request = parent.trial.instructions("guard", "regular")
                    if tag in ("fresh", "confirm"):
                        request.update(
                            recovery="none", acceptReturn=True, conserve=False
                        )
                    yield {
                        "day": "4A",
                        "study": tag,
                        "seed": seed,
                        "mode": mode,
                        "control": control,
                        "style": "regular",
                        "plan": "care",
                        "opening": "mass",
                        "version": "both",
                        "arm": "separate",
                        "option": "restore",
                        "request": request,
                        "duty": duty,
                        "watch": "wait" if duty == "fixed" else "relief",
                        "condition": "field",
                        "crossing": duty != "walls",
                    }


def key(q):
    return ("fresh" if q["study"] == "confirm" else q["study"], q["mode"], q["control"])


def extend(base):
    body = native.files(base)
    native.add(body, "receipt_hall.mjs")

    def patch(module, edits, header=""):
        path = "adventure/" + module + ".mjs"
        install(body, path, edits)
        body[path] = (header + "\n").encode() + body[path]

    # 'nextExecutor' remains the original assignment. Session now records
    # actual delivery to each named actor; assignment is checked separately.
    finish = body["adventure/icecrown_finish.mjs"].decode()
    old = finish[
        finish.index("predicates:crystals.map") : finish.index("},\n    briefing:")
    ]
    patch(
        "icecrown_finish",
        [
            ("openFrostwing({", "openFrostwing({duty,"),
            (old, "...witnesses(ids,crystals,refs['f2-development'].ref)"),
            ("finishPolicy(api,{", "finishPolicy(api,{duty,"),
        ],
        "import {witnesses} from './receipt_hall.mjs';",
    )
    patch(
        "icecrown_finish_policy",
        [
            (
                "crystals,nextExecutor,session,",
                "crystals,nextExecutor:original,session,",
            ),
            (
                "  const holder=()=>",
                """  let nextExecutor=original,changed=false;
  function visage(){
    if(changed||!roomCleared()||!rescued())return;
    changed=true;space.elf();log('visage',{place:space.copy(D)});
  }
  const holder=()=>""",
            ),
            ("function pc(id,ctx){", "function pc(id,ctx){visage();"),
            ("  function gift(){", "  function gift(){visage();"),
            (
                "if(recipient)transfer(D,recipient,'crystal-gift');",
                """if(recipient){
      const ready=giftCandidate(original);
      nextExecutor=appoint(config.duty,original,recipient,ready);
      log('assignment',{original,ready,recipient,appointed:nextExecutor});
      if(!transfer(D,recipient,'crystal-gift'))throw Error('split gift');
    }""",
            ),
            (
                "if(delivery==='handoff'&&holder()===id",
                "if(!delivered()&&delivery==='handoff'&&holder()===id",
            ),
        ],
        "import {appoint} from './receipt_hall.mjs';",
    )
    # The very same F2 square cannot go from impassable to traversable
    # merely because the observer crossed its 24-round checkpoint.
    patch(
        "aftermath_crown",
        [
            ("let serial = 0, rubble", "const terrain=[];let serial = 0, rubble"),
            (
                "records.push([serial",
                "terrain.push(Number(rubble(q)));records.push([serial",
            ),
            ("rubble(fn){", "terrain,rubble(fn){"),
        ],
    )
    patch(
        "icecrown_finish_policy",
        [
            (
                "changed=true;space.elf();",
                """changed=true;space.elf();
    space.walk.rubble(p=>config.duty!=='walls'&&ids.some(t=>unit(t).dead&&z(t)===real&&
      space.copy(t).x===p.x&&space.copy(t).y===p.y));""",
            ),
            ("seats.filter(t=>!t[2])", "seats.filter(t=>config.duty!=='walls'||!t[2])"),
            (
                "appoint(config.duty,",
                "appoint(config.duty==='walls'?'relief':config.duty,",
            ),
        ],
    )
    # Stop before an unsupported action. Advance only through the observed
    # time, so a character waking while another moves is still recorded.
    patch(
        "rescue_epilogue",
        [
            (
                "continueHall(host, policy, crossing)",
                "continueHall(host, policy, crossing, condition)",
            ),
            (
                "const start = h.session.now;",
                "const start=h.session.now, limit=stopAt(start,condition);",
            ),
            ("function meet(id, target) {", "function meet(id,target,limit){"),
            (
                "take(id, target, 'walk');",
                "if(h.session.now+6>limit)return null;take(id,target,'walk');",
            ),
            (
                "if (!candidate && a(holder).dead && policy === 'delegate')",
                "if (!candidate && policy==='relief')",
            ),
            (
                "    for (let turn = 0;",
                """    function covered(id,source,blocked){
      const met=meet(id,source,limit);
      if(met===false){outcome=blocked;return false;}
      if(met===null||h.session.now+6>limit){
        if(h.session.now<limit)h.session.advanceTo(limit);
        outcome='unobserved';return false;
      }
      return true;
    }
    for (let turn = 0;""",
            ),
            (
                """if (!meet(recipient, source)) {
          outcome = 'blocked';
          break;
        }""",
                "if(!covered(recipient,source,'blocked'))break;",
            ),
            (
                """if (!meet(payer, holder)) {
            outcome = 'blocked-recall';
            break;
          }""",
                "if(!covered(payer,holder,'blocked-recall'))break;",
            ),
            (
                "h.session.advanceTo(Math.min(...waiting.values()));",
                """const next=Math.min(...waiting.values());
      if(next>limit){
        if(h.session.now<limit)h.session.advanceTo(limit);
        outcome='unobserved';break;
      }
      h.session.advanceTo(next);""",
            ),
            (
                "      initial,",
                "      initial,condition,limit,witnesses:evidence(h.session),",
            ),
        ],
        "import {stopAt,evidence} from './receipt_hall.mjs';",
    )
    return native.seal(base.parent, body)


def build(root):
    return {k: extend(v) for k, v in parent.build(root).items()}


def scripts():
    files = parent.scripts()
    k = "aftermath_crown_probe.mjs"
    src = files[k].decode()
    for old, new in [
        ("openFrostwing({", "openFrostwing({duty:q.duty,"),
        (
            "moves:structuredClone(h.frost.space.walk.records)",
            "moves:(await load('adventure/receipt_hall')).legs(h.frost.space.walk)",
        ),
        ("'crystal-gift',", "'visage','assignment','crystal-gift',"),
        (
            "    later:h.watch(h,q.watch,q.crossing),",
            """    openingHash:digest(log.slice(0,log.findIndex(e=>e.kind==='visage')<0?log.length:log.findIndex(e=>e.kind==='visage'))),
    witnesses:(await load('adventure/receipt_hall')).evidence(h.session),
    later:h.watch(h,q.watch,q.crossing,q.condition),""",
        ),
    ]:
        require(src.count(old) == 1, "changed field observer")
        src = src.replace(old, new)
    files["receipt_field.mjs"] = src.encode()
    files[k] = (HERE / "receipt_probe.mjs").read_bytes()
    return files


def label():
    chapter = {
        n: digest(
            json.loads(
                (ROOT / f"5etools-{n}/data/adventure/adventure-icc.json").read_bytes()
            )["adventureData"][0]["data"][4]
        )
        for n in ("src", "cn")
    }
    require(
        chapter
        == {
            "src": "86df7f3331cf1053ad4bd2b6d4ed5f8d1165f74b1926e79743686f72f6939e7c",
            "cn": "660af8a1a78dd7cd8a995ecc56138be29311e2bb236e7ec3b35eadb954e72cd1",
        },
        "changed F2/F3 conditions",
    )
    return {
        "rankEligible": False,
        "primary": "relief",
        "panels": PANELS,
        "chapter": chapter,
        "parent": parent.label(),
        "inputs": digest(list(schedule())),
        "scripts": {k: sha(b) for k, b in scripts().items()},
        "engine": {
            k: sha((HERE / k).read_bytes())
            for k in ("receipt_trials.py", "receipt_hall.mjs")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    parent.earlier.execute(
        a.directory.resolve(), a.workers, "4A", label(), scripts(), build, schedule, key
    )
