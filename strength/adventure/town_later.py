"""Choose a trip to town before or after a short rest. Never copy the rest back in time."""

import sys
from pathlib import Path

from . import town_runs as town
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest

PROFILES = ("prior", "injured", "overnight", "cautious", "village")


def hurt(view):
    return any(2 * a["hp"] <= a["max"] for a in view["members"])


def needs(view):
    return hurt(view) or not any(a["word"] for a in view["members"])


def conservative(view):
    return (
        needs(view)
        or any(a["hp"] * 4 < 3 * a["max"] for a in view["members"])
        or not any(a["kit"] for a in view["members"])
    )


def decide(snapshot, order, profile):
    require(profile in PROFILES, "unknown decision rule")
    if not snapshot["won"]:
        return "loss"
    if order == "deliver" or profile == "village":
        return "direct"
    if profile == "injured" and hurt(snapshot["pre"]):
        return "direct"
    if profile in ("overnight", "cautious"):
        check = needs if profile == "overnight" else conservative
        if check(snapshot["rested"]):
            return "later"
    return "earlier"


def plan(home, work):
    data = town.start.choices(home, work / "starts")
    return {
        key: [
            (x, q, {i: decide(x, q["route"], i) for i in PROFILES}) for x, _, q in group
        ]
        for key, group in data.items()
    }


def patch(files):
    town.change(
        files,
        town.BOOK,
        [
            (
                """    retrieve(p.order==='deliver'||!rest);
    if(p.order==='pursue')p.paidRoad('tether');
    if(rest&&p.order==='pursue'){p.restStart();p.wait(p.now()+H);p.restFinish();retrieve();}
    p.depart();""",
                """    need(p.order==='deliver'&&rest,'weathered return');
    retrieve(false);
    p.paidRoad('tether');
    p.mark('pause');
    p.restStart();p.wait(p.now()+H);p.restFinish();retrieve();
    p.depart();
    p.paidRoad('retrieve-oxen');""",
            )
        ],
    )
    town.change(files, town.LOG, [("r.stockBefore,r.after", "r.stock,r.after")])


def select(k, group):
    side = "full" if k == "main" else "ref"
    return [town.question(side, q) for _, q, d in group if "later" in d.values()]


def run(home, work, n):
    out = work / "later"
    codes = town.edition(work / "together", out, patch)
    groups = plan(home, work)
    protocol = {"profiles": PROFILES, "choices": digest(groups)}
    if not (out / "plan.gz").is_file():
        record(out, "plan", protocol)
    require(digest(load(out, "plan")) == digest(protocol), "different departure")
    for k, group in groups.items():
        qs = select(k, group)
        for stage in ("aid", "faces"):
            label = stage + "-" + k
            if not qs:
                break
            data = town.launch(out, out, label, codes[label], qs, n)
            if stage == "aid":
                qs = town.extra(data)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
