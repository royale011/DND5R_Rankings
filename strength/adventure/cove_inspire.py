"""Compare when the Guide spends one real die with the same hide and lock rolls."""

import argparse
import json
from pathlib import Path

from . import cove_focus as focus
from . import cove_watch as start
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ORDERS = [("first", False), ("tools", False), ("reserve", False), ("reserve", True)]


def extend(files):
    files["cove_haze.mjs"] = (HERE / "cove_haze.mjs").read_bytes()
    install(
        files,
        "cove_attention.mjs",
        [
            (
                "import assert",
                "import {observe,lookInFog} from './cove_haze.mjs';\nimport assert",
            ),
            ("const reason = notice(", "const reason = observe("),
            (
                "      const result = direct",
                """      const fog=lookInFog({view,die,seed,key:'search/'+cue.feature+'/'+g.id});
      const result = direct""",
            ),
            ("die + g.passive - 10", "fog.used + g.passive - 10"),
            ("looks.push({ ...ev, cue,", "looks.push({ ...ev, fog,cue,"),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "import {westRoom",
                "import {trailTime} from './cove_haze.mjs';\nimport {westRoom",
            ),
            (
                "e.ft===15840?3600:e.ft===31680?7200:",
                "e.ft===15840?trailTime({miles:3,affected:[e.from,e.to].includes('cove')?1:0}):e.ft===31680?trailTime({miles:6,affected:1}):",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import assert",
                "import {travelReceipt}from './cove_haze.mjs';\nimport assert",
            ),
            (
                "  console.log(JSON.stringify({ seed: world.seed, label, ...result }));",
                "  console.log(JSON.stringify({seed:world.seed,label,...result,road:travelReceipt(s,result)}));",
            ),
        ],
    )
    files["cove_inspire.mjs"] = (HERE / "cove_inspire.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            (
                "import {westRoom",
                "import {encouragement} from './cove_inspire.mjs';\nimport {westRoom",
            ),
            (
                "checks.push(result);return result;",
                "const totalRoll=song.modify(result);checks.push(totalRoll);return totalRoll;",
            ),
            (
                "  const west=westRoom",
                "  const song=encouragement({seed,plan:situation.west.gift,clock,at,able,member,action,leaseFor,channelFree});\n  const west=westRoom",
            ),
            ("adapters:[...west.adapters", "adapters:[song.encourage,...west.adapters"),
            (
                "west.commit(id,d,actionId);",
                "song.complete(id,d.adapterId,actionId);west.commit(id,d,actionId);",
            ),
            (
                "party,session,league,west,pauseAttempts",
                "party,session,league,west,song,pauseAttempts",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  if (policy.veil) {\n    let spent = false;",
                "  if(policy.veil||policy.gift){\n    let spent = false, given=false;",
            ),
            (
                "      if (spent) return null;",
                """      if(policy.gift&&!given){
        const offer=call(v,'west-inspire');assert.ok(offer);given=true;return offer;
      }
      if (!policy.veil||spent) return null;""",
            ),
            (
                "    assert.ok(spent && bard.actor.con === 'Invisibility');",
                "    assert.ok(given===!!policy.gift && spent===policy.veil && (!spent||bard.actor.con==='Invisibility'));",
            ),
            (
                "    log: s.west.report(),",
                """    log: s.west.report(),gift:policy.gift?s.song.summary():null,
    debits:events.filter(e=>e.type==='mutation'&&e.actorId===W && e.adapterId==='west-inspire')
       .map(e=>[e.at,e.actionId,e.before.warlock.state.resources.inspire,e.after.warlock.state.resources.inspire,
            e.before.warlock.state.bonus,e.after.warlock.state.bonus]),""",
            ),
        ],
    )


def batches(probe):
    for m, ref, uid, native, q in start.parents():
        jobs = []
        for first in ((89251101,) if probe else (*start.SAMPLES, focus.FRESH)):
            for seed in range(first, first + (1 if probe else 32)):
                orders = [
                    ("working", gift, veil)
                    for gift, veil in [(None, False), (None, True), *ORDERS]
                ]
                if first in (89251101, focus.FRESH):
                    orders.extend(
                        (table, None, veil)
                        for table in ("posted", "absorbed", "listen")
                        for veil in (True, False)
                    )
                    # The clear-room control has no listen-veil arm.
                    orders.remove(("listen", None, True))
                for table, gift, veil in orders:
                    j = start.query(q, seed, table, veil)
                    j["world"]["situation"]["west"]["gift"] = gift
                    j["policy"]["gift"] = gift
                    jobs.append(j)
        yield m, ref, uid, native, jobs


def protocol(probe):
    pins = {}
    for lang in ("src", "cn"):
        f = ROOT / f"5etools-{lang}" / "data/class/class-bard.json"
        r = json.loads(f.read_bytes())["classFeature"]
        require(r[28]["source"] == r[34]["source"] == "XPHB", "wrong class")
        if lang == "src":
            require(
                r[28]["name"] == "Bardic Inspiration"
                and "d10" in str(r[28])
                and r[34]["name"] == "Font of Inspiration",
                "changed grant",
            )
        root = ROOT / f"5etools-{lang}" / "data"
        group = json.loads((root / "bestiary/legendarygroups.json").read_bytes())[
            "legendaryGroup"
        ][33]
        adventure = json.loads(
            (root / "adventure/adventure-drde-bts.json").read_bytes()
        )["adventureData"][0]["data"][1]["entries"][7]["entries"]
        book = json.loads((root / "book/book-xphb.json").read_bytes())["bookData"][0][
            "data"
        ][1]["entries"][15]["entries"]
        require(
            group["source"] == "XMM"
            and adventure[3]["id"] == "2b6"
            and book[6]["id"] == "05c"
            and book[2]["entries"][2]["id"] == "04e",
            "region or travel source",
        )
        if lang == "src":
            require(
                "Acrid Haze" in str(group["regionalEffects"])
                and "twice the usual time" in str(group)
                and "six miles" in adventure[1]
                and "3 miles" in str(book[6]),
                "changed travel rule",
            )
        pins[lang] = [
            sha(f.read_bytes()),
            digest(r[28]),
            digest(r[34]),
            digest(group),
            digest(adventure[3]),
            digest(adventure[1]),
            digest(book[6]),
            digest(book[2]["entries"][2]),
        ]
    return {
        "pilot": probe,
        "rankEligible": False,
        "prior": digest(focus.plan(False)),
        "features": pins,
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in ("cove_inspire.mjs", "cove_inspire.py", "cove_haze.mjs")
        },
        "requests": [[m, ref, digest(jobs)] for m, ref, _, _, jobs in batches(probe)],
    }


def run(base, path, workers, probe):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(base)
        and not (path / "complete.json").exists(),
        "fresh target",
    )
    path.mkdir(exist_ok=True, parents=True)
    data = protocol(probe)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(data))
    require((path / "plan.json").read_bytes() == encode(data), "changed schedule")
    stages = []
    for m, ref, uid, native, jobs in batches(probe):
        _, engine = focus.build(base, path, uid, native)
        manifest = verify_bundle(engine, engine.name)
        files = {k: (engine / k).read_bytes() for k in manifest}
        extend(files)
        child = start.seal(path, files)
        pins = []
        for i in range(0, len(jobs), 64):
            part = path / f"{child.name}-{i}.json"
            batch = jobs[i : i + 64]
            if not part.exists():
                rows = start.driver.jobs(
                    [*start.driver.NODE, str(child / "cove_west_run.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(part.read_bytes())
            require(
                len(rows) == len(batch) and digest(batch) == a and digest(rows) == b,
                "different grant or rolls",
            )
            pins.append([a, b])
            print(m, ref, i + len(rows), flush=True)
        verify_bundle(child, child.name)
        stages.append([m, ref, child.name, pins])
    write(path / "complete.json", encode([digest(data), stages]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    run(o.base.resolve(), o.work.resolve(), o.workers, o.pilot)
