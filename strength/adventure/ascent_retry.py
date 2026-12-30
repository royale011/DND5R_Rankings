"""One more paid climb before leaving. No reset of guards, dice, position or time."""

import sys
from pathlib import Path

from . import turn_capture as replay
from . import turn_delay as delay
from . import turn_plan as forecasts
from .chain_catalog import require
from .ritual_trials import load

ARMS = ("two", "h6", "priority", "support", "later", "timely", "team")


def origin(root, arm):
    require(arm in ARMS, "unpaired decision")
    if arm == "priority":
        return root / arm
    return (
        root
        / ("forecast" if arm in forecasts.ARMS else "defer" if arm == "h6" else "run")
        / arm
    )


def install(files):
    replay.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "    function approach(){\n      const order=npc.marchOrder();",
                "    function approach(){\n      let extended=false;\n      const order=npc.marchOrder();",
            ),
            (
                "            if(b.attempt>deal.retries||a.hp<=3)return 'shaft-open';",
                """            if(a.hp<=3)return 'shaft-open';
            if(b.attempt>deal.retries){
              if(extended||light<=s.now+360||b.attempt!==deal.retries+1)return 'shaft-open';
              extended=true;
              record('one-more-climb',{id,hp:a.hp,lightLeft:light-s.now,attempt:b.attempt});
            }""",
            ),
        ],
    )


def case(x):
    # This is a checkpoint filter only. The actual new decision is inside
    # approach(), before seeing the next check, and has no access to it.
    retreat = x["retreat"]
    if not retreat or retreat["reason"] != "shaft-open":
        return False
    step = next(
        t
        for t in reversed(x["trace"])
        if t["type"] == "shaft" and t["direction"] == "up"
    )
    index = ("wizard", "cleric", "warlock", "rogue").index(step["who"])
    return bool(
        step["damage"]
        and step["attempt"] == x["q"]["retries"] + 1
        and retreat["before"][index][0] > 3
    )


def chosen(base):
    touched = {
        delay.key(x) for _, batch in delay.families(base) for x in batch if case(x)
    }
    return [x["q"] for x in load(base, replay.TAG) if delay.key(x) in touched]


def setup(root, arm):
    home = origin(root, arm)
    dest = root / "ascent" / arm
    return home, dest, replay.old.road.old.edition(home, dest, install), chosen(home)


def run(root, arm, n):
    _, dest, codes, panel = setup(root, arm)
    print("starts", arm, len(panel), flush=True)
    if not panel:
        return
    xs = replay.panel(dest, replay.TAG, codes[replay.TAG], panel, n)
    for phase, requests in replay.old.road.faces(xs).items():
        label = phase + "-main"
        if requests:
            replay.panel(dest, label, codes[label], requests, n)
    print("ascent completed", arm, flush=True)


if __name__ == "__main__":
    for name in sys.argv[3:] or ARMS:
        run(Path(sys.argv[1]), name, int(sys.argv[2]))
