"""Same-history patient-first rescue, with two explicit prior histories of Magical Cunning."""

import argparse
import json
from pathlib import Path

from . import outpost_entry as gate
from . import outpost_trials as outer
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import encode, verify_bundle

LAB = outer.LAB
HISTORIES = ("spent", "available")


def subject(b):
    # Select only after re-creating the local decision moment. No check on
    # rogue location, remote injuries, award or initiative follows.
    if "sites" not in b:
        return False
    south = b["end"][:3]
    return (
        all(
            b["sites"][r[0]] == "retreat-safe" and not r[3] and (r[2] > 0 or r[4])
            for r in south
        )
        and south[0][2] == 0
    )


def edition(folder, history):
    require(history in HISTORIES, "undeclared recovery history")
    files = LAB.base.files(folder)
    install(
        files,
        "workshop.mjs",
        [
            (
                "zone:'prior',lastLongRestFinished:null,",
                """zone:'prior',lastLongRestFinished:null,
      ...(id==='warlock'?{cunningHistory:{usedSinceLastLongRest:PRIORUSE,sourceRef:'project:11a-explicit-rite-history'}}:{}),""".replace(
                    "PRIORUSE", json.dumps(history == "spent")
                ),
            ),
            (
                "adapters:[gather,returnAlone,",
                "adapters:[...member('warlock').magicalCunning.adapters,gather,returnAlone,",
            ),
            ("k===o.actorId||able(k)", "k===o.actorId||able(k)||consents(o.actorId,k)"),
            (
                "  const port=",
                """  // Consent at briefing, same destination, caster and uninterrupted extraction.
  const consents=(id,k)=>id==='warlock' && k==='wizard' && !member(k).actor.dead && member(k).actor.stable;
  const port=""",
            ),
            (
                "    const casters=initial.filter(",
                """    const helper=member('warlock');
    const rite=helper.magicalCunning;
    const beforeRite=rite.view();
    log.consent=['warlock','wizard','11a'];
    log.history=beforeRite.usage;
    if(!able('wizard')&&beforeRite.available&&beforeRite.slots<3){
      const [q]=session.quotes('warlock',{adapterId:'magical-cunning:warlock'});
      need(q&&q.duration===60,'rite not available');
      const key=session.start(q);
      session.advanceTo(clock()+q.duration);
      need(rite.view().usage==='used'&&rite.view().slots===beforeRite.slots+beforeRite.wouldRecover,'unsatisfied rite');
      log.rite={key,paid:60,prior:beforeRite.slots,left:rite.view().slots,events:rite.audit()};
    }
    const casters=initial.filter(""",
            ),
            (
                "const t=initial.find(k=>!casters.includes(k)&&zone(k)===port&&able(k))",
                """const t=initial.find(k=>zone(k)===port&&consents(id,k))
          ??initial.find(k=>!casters.includes(k)&&zone(k)===port&&able(k))""",
            ),
        ],
    )
    return LAB.base.seal(folder.parent, files)


def replay(root, work, workers, pilot=False):
    require(
        not work.exists()
        and not root.is_relative_to(ROOT)
        and not work.is_relative_to(ROOT),
        "outside workspace only",
    )
    work.mkdir()
    rows = []
    editions = {}
    from . import outpost_deadline

    for tag in ("all", "entry", "after"):
        spec = json.loads(
            (
                root / tag / ("design.json" if tag == "all" else "complete.json")
            ).read_bytes()
        )
        if tag == "after":
            spec["actors"] = {k: v for k, v, _ in spec["records"]}
        adapter = {"all": outer, "entry": gate, "after": outpost_deadline}[tag]
        entry = LAB.base.seal(work, adapter.driver()) / "driver.mjs"
        for file in sorted((root / tag).glob("*.jsonl")):
            trials = list(map(json.loads, file.read_bytes().splitlines()))
            keys = {r["q"]["seed"] for r in trials if subject(r)}
            if not keys:
                continue
            queries = [b["q"] for b in trials if b["q"]["seed"] in keys]
            who = queries[0]["who"]
            parent = (
                root
                / "all/bases/workshop_exit"
                / spec["versions" if tag == "all" else "actors"][who]
            )
            verify_bundle(parent, parent.name)
            for history in HISTORIES:
                k = tag, who, history
                if k not in editions:
                    editions[k] = edition(parent, history)
                folder = editions[k]
                result = outer.execute(entry, folder, queries, workers)
                verify_bundle(folder, folder.name)
                rows.append([tag, file.stem, history, folder.name, result])
                print(tag, file.stem, history, len(result), flush=True)
            if pilot:
                break
    write(
        work / "rescues.json",
        encode({"pilot": pilot, "rankEligible": False, "rows": rows}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    args = p.parse_args()
    replay(args.root.resolve(), args.work.resolve(), args.workers, args.pilot)
