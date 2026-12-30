"""Declare a rescue plan before a possible fall. The real turn still has to happen."""

import sys
from pathlib import Path

from . import turn_capture as source
from . import turn_delay as delay
from .chain_catalog import require

ARMS = ("always", "later", "timely", "team")


def patch(files):
    source.watch(files)
    source.rotate(files)
    files["adventure/turn_response.mjs"] = (
        source.HERE / "turn_response.mjs"
    ).read_bytes()
    files[source.TURNS] = (
        b"import {decide as emergency} from './turn_response.mjs';\n"
        + files[source.TURNS]
    )
    source.change(
        files,
        source.TURNS,
        [
            (
                "    if(forecast&&!forecast.ready.length&&",
                "    if(forecast&&emergency(deal.urgency,forecast)&&",
            ),
            (
                "      return {lineup:lineup.slice(),canRespond,ready:",
                """      // Forecast a future opportunity. A bonus action used on the current
      // turn is refreshed on the cleric's next turn. Do not spend it now.
      const healer=day.party[1];
      const info={standing:able(healer),slots:healer.slots[0],word:healer.prepared.has('Healing Word'),
        sameSide:!saved(ids[1])&&!saved(ids[head])&&pc[1][1]<12&&pc[head][1]<12,
        range:feet(pc[1],pc[head]),occupied:day.party.some((a,i)=>i!==head&&!a.hp&&!a.dead)};
      return {patient:head,healer:info,lineup:lineup.slice(),canRespond,ready:""",
            ),
        ],
    )


def eligible(mark):
    return mark["front"] and mark["wounded"] and mark["reason"] == "conserve"


def questions(run, arm):
    require(arm in ARMS, "unknown decision")
    groups = dict(delay.families(run / "support"))
    chosen = {
        delay.key(x)
        for batch in groups.values()
        for x in batch
        if any(eligible(t) for t in x["allocation"])
    }
    return [
        dict(x["q"], urgency=arm) for x in groups[source.TAG] if delay.key(x) in chosen
    ]


def bind(work, out):
    return source.old.road.old.edition(work / "ordered", out, patch)


def run(work, root, arm, n):
    folder = root / "forecast" / arm
    codes = bind(work, folder)
    qs = questions(root / "run", arm)
    print("decide", arm, len(qs), flush=True)
    xs = source.panel(folder, source.TAG, codes[source.TAG], qs, n)
    for phase, requests in source.old.road.faces(xs).items():
        if requests:
            source.panel(folder, phase + "-main", codes[phase + "-main"], requests, n)
    print("reviewed", arm, flush=True)


if __name__ == "__main__":
    for arm in sys.argv[4:] or ARMS:
        run(Path(sys.argv[1]), Path(sys.argv[2]), arm, int(sys.argv[3]))
