"""A single lost offer, with independent suffixes charged through handover."""

import sys
from pathlib import Path

from . import turn_capture as control
from .chain_catalog import require
from .ritual_trials import load

HERE = Path(__file__).parent
ARMS = ("snake", "rubble", "h2", "h6", "h8")


def source(arm):
    require(arm in ARMS, "wrong room")
    return "support" if arm == "snake" else "two"


def patch(files):
    ledger = "adventure/turn_tape.mjs"
    files[ledger] += b"\n" + (HERE / "turn_delay.js.inc").read_bytes()
    p = control.TURNS
    files[p] = b"import {waitOne} from './turn_tape.mjs';\n" + files[p]
    files[control.LOG] = (
        b"import {exception} from './turn_tape.mjs';\n" + files[control.LOG]
    )
    control.change(
        files,
        control.LOG,
        [("return {q,turnLedger:", "return {q,deferred:exception(t.day),turnLedger:")],
    )
    control.change(
        files,
        p,
        [
            (
                "  function cast(i,name,rank){",
                """  function offerWord(i,patient){
    const a=day.party[i],id=ids.indexOf(patient);
    if(i===1&&id>=0&&a.bonus&&a.can('Healing Word',1,{adventureFamily:'slot'})&&waitOne(day,id,deal.skipWord))return null;
    return cast(i,'Healing Word',1);
  }
  function cast(i,name,rank){""",
            ),
            (
                "        const rank=cast(i,'Healing Word',1);\n        if(rank){const points=castRoll",
                "        const rank=offerWord(i,patient.id);\n        if(rank){const points=castRoll",
            ),
            (
                "          const rank=cast(i,'Healing Word',1);\n          if(rank){\n            const amount=sum('word'",
                "          const rank=offerWord(i,ids[victim]);\n          if(rank){\n            const amount=sum('word'",
            ),
            (
                "          const rank=cast(i,'Healing Word',1);\n          if(rank){\n            need(rank===1,",
                "          const rank=offerWord(i,target);\n          if(rank){\n            need(rank===1,",
            ),
            (
                "          const rank=cast(i,'Healing Word',1);\n          if(rank){\n            const amount=dice(4,'restore'",
                "          const rank=offerWord(i,patient.id);\n          if(rank){\n            const amount=dice(4,'restore'",
            ),
        ],
    )
    text = files[p].decode()
    a = "const price=cast(i,'Healing Word',1);"
    require(text.count(a) == 2, "unexpected H4 offers")
    files[p] = text.replace(a, "const price=offerWord(i,ids[patient]);").encode()


def target(area, site):
    return area["name"] == ("h4" if site in ("snake", "rubble") else site)


def offer(x, site):
    # Start with real losses of consciousness, never infer that a priest
    # could act from the final spell inventory.
    for visit, area in enumerate(x["turnLedger"]):
        if not target(area, site):
            continue
        active = {}
        for j, row in enumerate(area["turns"]):
            if "start" in row:
                active.pop(row["seat"], None)
            for i, before, after in row["changes"]:
                if before[0] > 0 and not after[0] and not after[1]:
                    cause = next(
                        (
                            a[0]
                            for a in row["events"]
                            if a[1] == i and a[2] > 0 and not a[-1]
                        ),
                        None,
                    )
                    if area["name"] != "h4" or cause == site:
                        active[i] = j
                if i in active and (after[0] or after[1]):
                    if after[0] and any(u[1] == "Healing Word" for u in row["spells"]):
                        require(row["seat"] == 1 and i != 1, "self heal while down")
                        return {
                            "where": area["name"],
                            "visit": visit,
                            "patient": i,
                            "when": row["at"],
                            "step": j,
                            "drop": active[i],
                            "rd": row["rd"],
                            "ord": row["ord"],
                        }
                    del active[i]
    return None


def key(x):
    return x["q"]["grid"], x["q"]["seed"]


def families(path):
    original = load(path, control.TAG)
    yield control.TAG, original
    for phase, qs in control.old.road.faces(original).items():
        if qs:
            items = load(path, phase + "-main")
            require([a["q"] for a in items] == qs, "missing H3 outcomes")
            yield phase + "-main", items


def enroll(path, arm):
    touched = set()
    for _, items in families(path):
        touched.update(key(t) for t in items if offer(t, arm))
    return [
        dict(x["q"], skipWord=arm) for x in load(path, control.TAG) if key(x) in touched
    ]


def bind(folder, out):
    return control.old.road.old.edition(folder, out, patch)


def run(root, arm, n, limit):
    folder = root / "run" / source(arm)
    place = root / ("defer-small" if limit else "defer") / arm
    codes = bind(folder, place)
    qs = enroll(folder, arm)
    if limit:
        qs = qs[:limit]
    print("eligible", arm, len(qs), flush=True)
    if not qs:
        return
    xs = control.panel(place, control.TAG, codes[control.TAG], qs, n)
    for phase, requests in control.old.road.faces(xs).items():
        if requests:
            control.panel(place, phase + "-main", codes[phase + "-main"], requests, n)
    print("deferred", arm, len(qs), flush=True)


if __name__ == "__main__":
    for arm in sys.argv[4:] or ARMS:
        run(Path(sys.argv[1]), arm, int(sys.argv[2]), int(sys.argv[3]))
