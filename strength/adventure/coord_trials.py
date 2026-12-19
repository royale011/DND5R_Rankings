"""4D. Ship the same action menu to both parties, restrict the information first."""

import argparse
import base64
import gzip
import json
from pathlib import Path

from . import burden_sheets as source
from . import passage_audit, signs_lead
from . import signs_identity as identity
from . import signs_study as study
from . import signs_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = trial.LAB
STARTS = (40513001, 41756001)
RINGS = {
    "late": passage_audit.ORDER,
    "early": signs_lead.ORDER,
    "between": ("wizard", "Trobriand", "ordinary-shell", "rogue", "cleric", "warlock"),
}
PLANS = ("direct", "clock", "posted", "link", "patient", "signal", "pressure")
CHANNEL = "Rary's Telepathic Bond"


def book():
    group = source.read("spells/spells-xphb.json")["spell"]
    result = {}
    for n, name in [(281, CHANNEL), (300, "Sending"), (384, "Wish")]:
        x = group[n]
        require(
            x["name"] == name
            and x["source"] == "XPHB"
            and x["time"] == [{"number": 1, "unit": "action"}],
            "changed spell",
        )
        result[name] = {
            "row": x,
            "sha256": digest(x),
            "ref": f"5etools-src/data/spells/spells-xphb.json#/spell/{n}",
        }
    return result


def pins():
    chapter = source.read("adventure/adventure-wdmm.json")["adventureData"][0]["data"][
        0
    ]["entries"][7]["entries"][1]
    di = source.read("class/class-cleric.json")["classFeature"][39]
    require(
        chapter["id"] == "018"
        and chapter["entries"][4]["id"] == "019"
        and di["name"] == "Divine Intervention"
        and di["source"] == "XPHB",
        "source drift",
    )
    return {
        "pictures": identity.inscription.source(),
        "spells": {k: v["sha256"] for k, v in book().items()},
        "018": digest(chapter),
        "cleric39": digest(di),
    }


def bind(parent):
    files = LAB.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    native = parent.parent / cfg["native"]
    verify_bundle(native, native.name)
    choices = json.loads((native / "packet.json").read_bytes())["selections"]
    wizard = choices["Wizard:17:0:0:0:0"]
    record = wizard["access"]["representedSpellbook"]
    require(
        len(record) == 38
        and CHANNEL not in record
        and "Wish" in wizard["access"]["selectedBuild"]["selected"]
        and any(
            d["resource"] == CHANNEL and d["sourceRef"]["name"] == "Wish"
            for d in wizard["direct"]
        ),
        "unsupported spellbook",
    )
    cfg["rules"].update(book())
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            ("const wounded=id==='cleric' && room==='13'", "const wounded=room==='13'"),
            (
                "  const armor=cast(",
                (HERE / "coord_magic.js.inc").read_text() + "  const armor=cast(",
            ),
            ("adapters:[dispel,testShell,", "adapters:[link,call,dispel,testShell,"),
            (
                "return {party,inventory,baggage,",
                "return {contact:()=>structuredClone(links),party,inventory,baggage,",
            ),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = identity.driver("hunch", "51b")
    files["coord_plan.mjs"] = (HERE / "coord_plan.mjs").read_bytes()
    files["driver.mjs"] = (
        b"import {opening,report} from './coord_plan.mjs';\n" + files["driver.mjs"]
    )
    install(
        files,
        "driver.mjs",
        [
            ("    items: [],", "    initiative:q.initiative,items: [],"),
            (
                "  const begin=start(h);",
                (HERE / "coord_before.js.inc").read_text() + "  const begin=start(h);",
            ),
            ("assert.equal(epoch,6);", "assert.equal(epoch,linkCost?12:6);"),
            (
                "  let probed=null;const sightings=[];",
                "  let probed=null;const sightings=[];const windows=[];const reports=[];",
            ),
            (
                "    if(t.round===0 && here.room==='13'){",
                (HERE / "coord_window.js.inc").read_text()
                + "    if(t.round===0 && here.room==='13'){",
            ),
            ("likeness({rogue:'51b'},id,here)", "likeness({rogue:q.memory},id,here)"),
            (
                "        if(identification)spend(find('dagger-body'));",
                "        const struck=!!identification&&spend(find('dagger-body'));",
            ),
            (
                "        else if(here.body!=='destroyed')spend(find('life-dodge'));",
                (HERE / "coord_speak.js.inc").read_text(),
            ),
            (
                "e.cost?.slotRank ?? e.cost?.rank,",
                "e.cost?.route==='intervention'?0:(e.cost?.slotRank ?? e.cost?.rank),",
            ),
            (
                "const observation = {probed,sightings,",
                "const observation = {probed,sightings,contact:h.contact(),reports,windows,linkCost,",
            ),
            ("['vessel-test','studied'", "['initiative-dice','vessel-test','studied'"),
            (
                "{q,sightings:b.sightings,",
                "{q,linkCost:b.linkCost,contact:b.contact,reports:b.reports,windows:b.windows,sightings:b.sightings,",
            ),
        ],
    )
    # Compress each log while preserving the physical worker's 64 KiB cap.
    install(
        files,
        "driver.mjs",
        [
            (
                "console.log(JSON.stringify({q,",
                "console.log(JSON.stringify(gzipSync(JSON.stringify({q,",
            ),
            ("effects,tape:b.tape}));", "effects,tape:b.tape})).toString('base64')));"),
        ],
    )
    return files


def query(who, order, plan, mark, n):
    require(
        mark in identity.MEMORY and plan in PLANS and order in RINGS, "not registered"
    )
    return [
        {
            **trial.queries("fresh", who)[0],
            "memory": mark,
            "coord": plan,
            "initiative": list(RINGS[order]),
            "seed": start + j,
        }
        for start in STARTS
        for j in range(n)
    ]


def build(root):
    originals, _ = trial.setup(root)
    actors = {
        who: bind(
            study.bind(
                study.scene.assemble(
                    study.scene.shield.version(base, "hit"), "guard", "column"
                ),
                "hunch",
            )
        )
        for who, base in originals.items()
    }
    return actors, LAB.base.seal(root, driver()) / "driver.mjs"


def replay(entry, actor, queries, workers):
    rows = LAB.stone_days.jobs(
        [*LAB.stone_days.NODE, str(entry), str(actor)], queries, workers, 7
    )
    rows = [
        json.loads(gzip.decompress(base64.b64decode(row, validate=True)))
        for row in rows
    ]
    verify_bundle(actor, actor.name)
    require([r["q"] for r in rows] == queries, "lost opening")
    return rows


def schedule():
    # Both independent 64-start panels, receipt target and posture fixed
    # before the first trial. Hold the clock even on a failed communication.
    for who in trial.SEATS:
        for order in RINGS:
            for p in PLANS:
                yield who, order, p, "51b"
        # No prior likeness. Both sides know the scout cannot identify
        # the target. Repeat the comparison without paying for a spell.
        for p in ("direct", "clock"):
            yield who, "late", p, "name"


def run(root, workers):
    require(
        not root.exists() and not root.is_relative_to(ROOT),
        "fresh external folder required",
    )
    actors, entry = build(root)
    design = {
        "sources": pins(),
        "actors": {k: v.name for k, v in actors.items()},
        "entry": entry.parent.name,
        "schedule": list(schedule()),
        "panels": STARTS,
        "n": 64,
        "rankEligible": False,
    }
    write(root / "design.json", encode(design))
    batches = []
    for key in schedule():
        who, order, plan, mark = key
        rows = replay(entry, actors[who], query(who, order, plan, mark, 64), workers)
        path = "-".join(key)
        write(root / (path + ".jsonl"), LAB.stone_days.lines(rows))
        batches.append([path, digest(rows)])
        print(path, len(rows), flush=True)
    write(
        root / "complete.json", encode({"design": digest(design), "batches": batches})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    q = p.parse_args()
    run(q.out.resolve(), q.workers)
