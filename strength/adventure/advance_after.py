"""Bound the first H3 opportunity. Rebuild the entire live party, including a paid armor alternative."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import advance_runs as pre
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = pre.p
PLANS = ("screen", "armor", "parley")


def binding(path, folder):
    files = opened(path)
    change = p.I.trial.ed.change
    book = "adventure/ambush.mjs"
    arena = "adventure/ambush_turns.mjs"
    if "import {peer}" not in files[book].decode():
        files[book] = b"import {peer} from './field_picker.mjs';\n" + files[book]
    change(
        files,
        book,
        [
            (
                "  localTask('pass-light',",
                (pre.HERE / "advance_after.js.inc").read_text() + "  localTask('pass-light',",
            ),
            ("lightUntil:()=>light,policy", "lightUntil:()=>light,litTool,policy"),
            (
                "while(s.nativeActive)wait(s.now+1);\n    return decision;",
                "while(s.nativeActive)wait(s.now+1);\n    finishPost();\n    return decision;",
            ),
            (
                "    p.prepareTrail('junction');",
                "    if(t.tryArmor)act('self-mage-armor');\n    p.prepareTrail('junction');",
            ),
            (
                "  return Object.freeze({player:Object.freeze({processCaptive,",
                "  return Object.freeze({tryArmor:deal.follow==='armor',player:Object.freeze({processCaptive,",
            ),
        ],
    )
    change(
        files,
        arena,
        [
            ("stock,sourceStatus,lightUntil,policy", "stock,sourceStatus,lightUntil,litTool,policy"),
            ("lamp=id;litTo=frame.now+3600;own(", "lamp=id;litTo=frame.now+3600;litTool(litTo);own("),
        ],
    )
    change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "  return {q,contact:c.post,",
                """  const armor=t.session.audit().filter(e=>e.adapterId==='self-mage-armor'&&['payment','completion'].includes(e.type)).map(e=>[e.type,e.at,e.actorId,
        e.before.wizard.state.slots,e.after.wizard.state.slots,e.after.wizard.state.defense]);
  return {q,armor,follow:x.trip.follow,contact:c.post,""",
            )
        ],
    )
    return seal(folder, files).name


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    links = {k: binding(parent / "programs" / v, folder) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", links)
    require(load(out, "links") == links, "program changed")
    return links


def batches():
    return product(PLANS, pre.earlier.early.LOCATIONS, p.I.SIDES)


def eligible(x, plan):
    if plan == "armor":
        return x["q"]["driver"] != "wizard"
    o = x["contact"]["operation"]
    if o["stop"] != "controlled" or not any(t["type"] in ("lit", "uncover") for t in o["log"]):
        return False
    return plan == "screen" or any(a["hp"] > 0 and a["point"][1] == 11 for a in o["end"]["players"])


def select(root, plan, case, side):
    rows = load(root, f"ordinary-{case}-{side}")
    require([x["q"] for x in rows] == pre.queries("ordinary", case, side), "wrong trail")
    return [
        dict(x["q"], follow=plan)
        for x in rows
        if eligible(x, plan) and not (plan == "armor" and side == "ref")
    ]


def run(root, out, n, plans):
    require(1 <= n <= 16, "physical")
    codes = programmes(root, out)
    for a, c, s in batches():
        if plans and a not in plans:
            continue
        key = f"{a}-{c}-{s}"
        qs = select(root, a, c, s)
        if not (out / (key + ".gz")).exists():
            rows = p.I.j.stage.ed.ed.grid.play(out, codes, qs, s, n) if qs else []
            record(out, key, rows)
        data = load(out, key)
        require([x["q"] for x in data] == qs, "partial")
        print(key, len(qs), sum(bool(x["armor"]) for x in data), digest(data), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
