"""Bind the local optimizations only to the sealed, verified inputs."""

import sys
from pathlib import Path

import batch
import bench

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.storage import checksum

HERE = Path(__file__).resolve().parent
BASE = "12ee3fd427e185c86e0a134e5821b055e4e0d496fb71a7ab2a48545b4ade9dbe"
edit = bench.edit


def add(data, n):
    k = "adventure/" + n + ".mjs"
    require(k not in data, "file conflict")
    data[k] = (HERE / (n + ".mjs")).read_bytes()


def insert(text, a, b, code):
    require(text.count(a) == 1, "unknown scope")
    i = text.index(a)
    j = text.index(b, i)
    return text[:i] + code + text[j:]


def town(data):
    add(data, "streets")
    key = "adventure/giants_turns.mjs"
    text = data[key].decode()
    text = insert(
        text,
        "  const tile=b=>[b.id,b.xy[0],b.xy[1],b.width,b.z??0];",
        "  if(process.env.RAID_PATH",
        """
  way.push(...proposal({r,known,linked,buildings,bodies:bodies(),hostile,able,prior,budget,desired,
    goal,point:goal.excavation?pit:goal,subject,offset:riderReach?r.riderOffset:[0,0],
    rule:mode,estimate:distanceAt,reference:estimate=>{
        const result=[];
        planWalk(r,known,blockAt,hostile,result,budget,prior,goal,desired,estimate);
        return result;
    }}));

""",
    )
    data[key] = ("import {walk as proposal} from './streets.mjs';\n" + text).encode()


def road(data, variant):
    add(data, "optics")
    key = "adventure/steading_geometry.mjs"
    text = edit(
        data[key].decode(),
        " const journeys=new Map();",
        " const journeys=new Map(), itin=topology(graph,[split,bridgeSpan]);",
    )
    text = edit(
        text, "keys.set(to,search(from,to));", "keys.set(to,itin(from,to,search));"
    )
    data[key] = (
        "import {topology,optical} from './optics.mjs';\n"
        + text
        + "\nexport const opaque=optical(rayBox);\n"
    ).encode()
    k = "adventure/steading_turns.mjs"
    code = data[k].decode()
    if variant != "links":
        code = edit(
            code,
            "cover ? cover(a,b) : creatureCover(a,b,bodies()).total",
            "cover ? cover(a,b) : opaque(a,b,bodies(),creatureCover)",
        )
        expr = (
            "bodies => (a,b)=>opaque(a,b,bodies,creatureCover)"
            if variant == "both"
            else "coverReader((a,b,rows)=>({total:opaque(a,b,rows,creatureCover)}))"
        )
        code = edit(
            code,
            "const readCover = coverReader(creatureCover);",
            "const readCover = " + expr + ";",
        )
    if variant == "observe":
        code = insert(
            code,
            "function observe() {",
            " function drop(r)",
            (HERE / "perception.inc").read_text(),
        )

        code = edit(code, "  sets.clear();", "  repeated=false;sets.clear();")
        code = edit(
            code,
            "variant=next;previousSpells",
            "repeated=false;previousStamp=undefined;geometryKeys.length=0;variant=next;previousSpells",
        )
        code = edit(
            code,
            "  idleShift(now, dt) {",
            "  idleShift(now, dt) {repeated=false;previousStamp=undefined;",
        )
    data[k] = ("import {opaque} from './steading_geometry.mjs';\n" + code).encode()


def driver(text, day):
    if day == "2A":
        text = edit(
            text,
            "    delta.begin(mode,q.seed);",
            "    field.begin(q.seed);delta.begin(mode,q.seed);",
        )
        return (
            edit(
                text,
                "const diary=await load('adventure/turn_tape');",
                "const field=await load('adventure/pool');\nconst diary=await load('adventure/turn_tape');",
            )
            + "\nfield.finish();\n"
        )
    text = edit(
        text,
        "const {seed,scenario}=spec.q;",
        "const {seed,scenario}=spec.q;field.begin(seed);",
    )
    return (
        edit(
            text,
            "const seat=await load('seat');",
            "const field=await load('pool');const seat=await load('seat');",
        )
        + "\nfield.finish();\n"
    )


def setup(src, out, expected, variant="both"):
    batch.check(out)
    require(
        checksum(src / "setup.json") == expected
        and variant in ("both", "links", "layered", "observe"),
        "unknown terrain",
    )
    ref = bench.load(src / "setup.json")
    out.mkdir()
    meta = {
        "units": {},
        "driver": {},
        "source": expected,
        "variant": variant,
        "rankEligible": False,
    }
    for name, edition in ref["units"].items():
        data = opened(src / edition)
        add(data, "pool")
        if name.startswith("road/"):
            road(data, variant)
        else:
            town(data)
        meta["units"][name] = seal(out, data).name
    for day in bench.DAY:
        path = src / (day + ".mjs")
        require(checksum(path) == ref["driver"][day], "driver changed")
        new = out / path.name
        new.write_text(driver(path.read_text(), day))
        meta["driver"][day] = checksum(new)
    (out / "setup.json").write_bytes(encode(meta))
    print(variant, checksum(out / "setup.json"), flush=True)


if __name__ == "__main__":
    setup(Path(sys.argv[1]), Path(sys.argv[2]), BASE, *sys.argv[3:])
