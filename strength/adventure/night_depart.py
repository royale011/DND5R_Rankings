"""Separate a team's decision to end the attempt from loss of its familiar."""

import json

from . import museum_credit as credit
from . import museum_outfit as gear
from . import night_driver as pilot
from . import night_edition as ed
from . import night_pursuit as hunt
from . import night_rope as rope
from . import ruling_seat as seat
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    f = opened(ed.build(root, True))
    change(
        f,
        "museum_watch.mjs",
        [
            (
                "if(pos(egg).holder===receiver&&ids.every",
                "if((pos(egg).holder===receiver||guards.includes(pos(egg).holder))&&ids.every",
            ),
            (
                "    const z=at(egg);\n    const exposed=",
                """    const z=at(egg);
    // NPC-only changes beyond the verified range cannot influence
    // this branch: the whole team has gone home and will not return.
    // Do not award this to a party still inside, being chased or exposed.
    if(guards.includes(pos(egg).holder)&&ids.every(id=>[...outside,'side'].includes(at(id))))
      return {ok:true,information:[{sourceRef:ref('pulse'),offstage:true,zone:z}]};
    const exposed=""",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def retreat(q, cards, *, recall=False):
    e = q["expedition"]
    require(
        e["bird"]
        and (
            e["stop"] == "held-in-V13"
            if recall
            else e["stop"] in ("dropped-in-V13", "dropped-in-hall", "dropped-in-V12")
        )
        and e["recovery"]
        and e["path"][-1][1] == "secure",
        "unsettled object",
    )
    p = e["prep"]
    seed, n, alt = q["seed"], q["repeat"], q["alternate"]
    line = rope.rope(q, n, cards, p)
    target = next(t for t, k, to in e["path"] if k == "take")
    x = hunt.rooftop(
        seed, n, p["runner"], alt, 0, target, cards["Wizard"], bird=True, press=False
    )
    require(x["ground"] and not x["seen"] and x["stop"] == "clear", "pursuit")
    steps = pilot.guide_steps(p["agent"], line, alt)
    steps.extend([t, id, "move", zone] for t, id, zone in x["ticks"])
    retreat = dict(
        steps=steps,
        until=max(e["cut"], x["end"]),
        response="clear",
        trace=digest([line, x]),
        cost=line["paid"],
        line=line["spans"] * (line["length"] - line["allowance"]),
        feet=20,
        vacant=True,
    )
    return q | dict(
        expedition=e | dict(night=retreat),
        exitPolicy={"recall": True} if recall else {"endAfterLoss": True},
    )


def requests(cards, spell):
    for q in seat.candidates():
        for alt in (False, True):
            for i in range(seat.batch.RUNS):
                req = seat.launch(q, i, alt, cards, spell)
                if req["expedition"]["stop"].startswith("dropped-"):
                    yield retreat(req, cards)


def driver():
    s = ed.driver(True)
    s = s.replace(
        "const packet={q,night:",
        """const stopped=r.events.filter(e=>e.type==='world'&&e.adapterId==='unbound-egg-pulse');
 assert.equal(stopped.length,9);
 assert.ok(stopped.every((e,i)=>e.at===16200+i*600&&e.information.some(x=>x.offstage)));
 const packet={q,pulses:stopped.map(e=>e.at),night:""",
    )
    return s


def run(root, workers):
    qs = list(
        requests(gear.profiles(root), json.loads((root / "wizard.json").read_bytes()))
    )
    credit.execute(root, workers, build(root), "withdraw", driver(), qs)
