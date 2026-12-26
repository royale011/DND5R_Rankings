"""Attach paid pursuit events to the sealed 1C party and its actual objective observer."""

from pathlib import Path

from . import night_watch as watch
from . import support_aisle as aisle
from . import support_gate as gate
from . import watchhouse_escort as escort
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
IDS = {"post": watch.NAMES["V8-1"], "tail": watch.NAMES["V12-1"], "corner": "V11-1"}


def build(root, music):
    f = opened(gate.build(root, music))
    changes = [
        (
            "  const snapshot=id=>member(id).io.snapshot();",
            """  let unconsciousRunner=false;
  const snapshot=id=>{
    const x=member(id).io.snapshot();
    return id==='three'&&unconsciousRunner?
      {...x,version:'knocked-out/'+x.version,state:{...x.state,incapacitated:true,unconscious:true,prone:true}}:x;
  };""",
        ),
        ("snapshot:()=>wire(a.io.snapshot())", "snapshot:()=>wire(snapshot(a.id))"),
        (
            "  const room=cases(",
            (HERE / "watchhouse_duty.js.inc").read_text() + "  const room=cases(",
        ),
        (
            "front:pos(extra),night:departure()",
            "watchDuty:{dutyLog,detainedAt,unconsciousRunner,net,unlockedGate},front:pos(extra),night:departure()",
        ),
    ]
    if music:
        changes.extend(
            [
                (
                    "if(pulse&&rr.later&&to==='east-aisle')beat();",
                    "if(pulse&&rr.later&&to===rr.pulseRoom)beat();",
                ),
                (
                    "(rr.later?'east-aisle':'gallery')",
                    "(rr.later?rr.pulseRoom:'gallery')",
                ),
            ]
        )
    change(f, "museum.mjs", changes)
    return seal(root / "museum-code", f)


def driver(music):
    return (
        gate.script(music)
        .replace(
            "'runner-post','aisle-duty'", "'watch-duty','runner-post','aisle-duty'"
        )
        .replace("front:r.front,night:", "watchDuty:r.watchDuty,front:r.front,night:")
    )


def orders(v, alt):
    rows = []
    if "corner" in v["loc"]:
        data = v["shifts"]["V11-1"]
        rows.extend(
            [
                [data["arrive"] - 6, "walk", "V11-1", "north-passage"],
                [data["arrive"], "walk", "V11-1", "east-aisle"],
            ]
        )
    current = "east-aisle"
    line = aisle.course(bool(v["spot"]))
    pulse = "east-aisle"
    cell = None
    for e in v["steps"]:
        t, key, *rest = e
        if key == "follow":
            begin, finish = map(tuple, rest[:2])
            if begin == finish:
                continue
            for j in range(9, len(line)):
                if line[j].to == finish:
                    break
            else:
                raise ValueError("unknown pursuit")
            previous = cell or 9
            for k in range(previous, j + 1):
                room = gate.attic.PLACES.get(line[k].part)
                if room and room != current:
                    rows.append([t, "walk", IDS["tail"], room])
                    current = room
            cell = j
        elif key == "strike":
            who, face, ac, hp, out, _, damage, src, dst = rest
            rows.append(
                [t, key, IDS[who], [ac, face, damage, out, hp, list(src), list(dst)]]
            )
        elif key == "heal":
            before, after, rolls, _ = rest
            rows.append([t, key, "three", [before, after, rolls]])
        elif key == "grab" and v["spent"] and v["spent"][2] == e[3]:
            pulse = escort.zone(e[7])
        elif (
            key == "move"
            and v["spent"]
            and v["spent"][2].startswith("aid/free/")
            and t < v["spent"][0]
        ):
            pulse = escort.zone(e[6])
    r = escort.carry(v, alt)
    if r:
        room = escort.zone(r["ground"])
        require(escort.zone(v["loc"]["tail"]) == current, "custodian off route")
        if current != room:
            require(r["keeper"] == "tail", "guard not in reach")
            rows.append([r["take"][2][0], "reach", IDS["tail"], current])
        rows.extend(
            [
                [r["take"][1][0], "secure", IDS["tail"], v["stop"]],
                [
                    r["take"][2][0],
                    "pick" if room != current else r["take"][2][1],
                    IDS[r["keeper"]],
                    None,
                ],
                [r["toggle"], "toggle", "V1-1", None],
                [r["unlock"], "unlock", "V1-1", None],
            ]
        )
        # Track each side of a doorway. The prisoner follows one square behind.
        for t, start, end, _ in r["legs"]:
            for j in range(start, end):
                nxt = escort.zone(r["escort"][j + 1])
                if current != nxt:
                    rows.append([t, "drag", IDS["tail"], nxt])
                    current = nxt
                z = escort.zone(r["escort"][j])
                if z != room:
                    rows.append([t, "drag", "three", z])
                    room = z
        require(room == current == "street", "no paid way out")
        rows.extend(
            [
                [r["door"], "road", IDS["tail"], "watch-door"],
                [r["arrival"], "road", IDS["tail"], "watch"],
                [r["intake"], "intake", IDS[r["keeper"]], None],
            ]
        )
    return sorted(rows, key=lambda e: e[0]), pulse


def bind(base, n, alt, plan, source, v, cards, subject):
    q = gate.route(base, n, alt, plan, source, v, cards, subject)
    e = q["expedition"]
    e["orders"], e["pulseRoom"] = orders(v, alt)
    if e["orders"]:
        e["cut"] = e["night"]["until"] = max(e["cut"], e["orders"][-1][0])
    return q
