"""What if all four also walk back to the junction before tackling H4?
Assume the same clear return used by the original split. A pressure control,
not a permanent cleared-room guarantee.
"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dst = out / "programs"
    dst.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, k in load(parent, "links").items():
        folder = parent / "programs" / k
        verify_bundle(folder, k)
        files = opened(folder)
        f.change(
            files,
            "adventure/ambush.mjs",
            [
                (
                    "    if(trip.meeting&&from==='junction'&&to==='threshold')delta=6000;",
                    "    if((trip.meeting||trip.backAgain)&&from==='junction'&&to==='threshold')delta=6000;",
                ),
                (
                    "    if(z==='threshold'&&driver&&trip.verdict?.decision==='meet')",
                    """    if(trip.verdict?.decision==='meet'&&deal.route==='deliver'&&metShop&&!trip.backAgain&&z==='threshold')
      return [{to:'junction'}];
    if(trip.backAgain&&z==='junction'&&!npc.status().h6.started)return [{to:'threshold'}];
    if(z==='threshold'&&driver&&trip.verdict?.decision==='meet')""",
                ),
                (
                    "  function waitAtFork(){",
                    """  function recoverAtFork(){
    need(!driver&&deal.route==='deliver'&&metShop&&ids.every(i=>here(i,'junction'))&&!trip.backAgain,'no safe fork');
    mark('return');
    overnight('junction');
    trip.backAgain=s.now;
    mark('fresh');
  }
  function waitAtFork(){""",
                ),
                ("mark,waitAtFork,order:plan.order", "mark,waitAtFork,recoverAtFork,order:plan.order"),
                (
                    "    if(p.ids.length===3){",
                    """    if(p.order==='deliver'){
      if(!go('junction'))return stop('cannot-withdraw');
      p.recoverAtFork();
      if(!go('threshold'))return stop('no-return');
    }else if(p.ids.length===3){""",
                ),
            ],
        )
        codes[key] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "new fork")
    return codes


def tasks(home):
    for side in f.SIDES:
        for level in (1, 2):
            g = "together", "scout", side, level
            rows = [x for x in c.events(home, g) if x.get("west")]
            for label in ("aid", "faces"):
                yield (
                    c.name(g) + "-" + label,
                    side,
                    level,
                    label + "-" + ("main" if side == "full" else str(level)),
                    [x for x in rows if ("d4" in x["q"]) == (label == "faces")],
                )


def verify(x, y):
    require(
        all(
            x[k] == y[k]
            for k in ("q", "contact", "look", "exit", "cargo", "road", "move", "meeting", "obstacles")
        )
        and y["marks"][:3] == x["marks"][:3],
        "intervened early",
    )
    a, b = [next(e for e in y["marks"] if e["label"] == name) for name in ("return", "fresh")]
    shelter, town = y["rest"][:2]
    require(
        shelter[0] == "village"
        and town[0] == "junction"
        and town[1] >= shelter[2] + 16 * 3600
        and a["at"] <= town[1]
        and b["at"] == town[2]
        and b["marchTime"] == 0
        and a["stock"] == b["stock"]
        and a["marchTime"] == 26400
        and all(t[1] == "junction" for t in a["people"])
        and y["west"]["at"] >= b["at"] + 6000,
        "unpaid return",
    )
    path = [r for r in y["legs"] if r["from"] == "junction" and r["to"] == "threshold"]
    require(
        len(path) == 1 and path[0]["spent"] == path[0]["delta"] == 6000 and path[0]["at"] >= b["at"] + 6000,
        "missing trek",
    )


def run(home, n):
    require(1 <= n <= 16, "physical")
    dest = home / "night"
    codes = binding(home / "care", dest)
    for label, s, l, key, rows in tasks(home):
        data = c.launch(dest, label, codes[key], [x["q"] for x in rows], n)
        for x, y in zip(rows, data, strict=True):
            verify(x, y)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
