"""Can the wizard afford to save offensive slots for later? Matched 1A diagnostic."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_records as review
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

start = review.start
f = review.follow.f
launch = review.ridge.control.launch


def hold(files):
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);",
                "    if(i===0&&range<=120&&!(current==='road'&&deal.holdMissile)){const rank=cast(i,'Magic Missile',1);",
            )
        ],
    )


def last_slot(files):
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    if(i===0&&range<=120&&!(current==='road'&&deal.holdMissile)){const rank=cast(i,'Magic Missile',1);",
                """    let waitForDanger=false;
    if(i===0&&range<=120&&current==='road'&&a.slots[0]){
      need(deal.holdMissile==='last','incorrect policy');
      const threats=active().length,ready=day.party.filter(t=>able(t)).length;
      waitForDanger=a.slots[0]===1&&threats<=2&&ready===4;
      (observed.economy??=[]).push({at:frame.now,range,charges:a.slots[0],threats,ready,waitForDanger});
    }
    if(i===0&&range<=120&&!waitForDanger){const rank=cast(i,'Magic Missile',1);""",
            )
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "  return {q,",
                "  return {q,economy:t.referee.registry.custody.observed.economy??[],",
            )
        ],
    )


def bind(home, work, out, post, adaptive=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external data")
    target = out / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for label, folder, tag in (
        ("road", home / "day" / "probe", "main"),
        ("day", work / post / "second", "aid-main"),
        ("first", work / post / "second", "faces-main"),
        ("next", work / post / "more", "aid-main"),
        ("loss", work / "loss", "aid-main"),
    ):
        h = load(folder, "links")[tag]
        if label == "road":
            require(h == start.codes(home)["main"], "changed probe")
        original = folder / "programs" / h
        verify_bundle(original, h)
        files = opened(original)
        hold(files)
        if adaptive:
            last_slot(files)
        if label in ("day", "first", "next"):
            f.change(
                files,
                "adventure/ambush.mjs",
                [
                    (
                        "(w.remainingGuard&&!w.earlier&&!w.surge)",
                        "(w.remainingGuard&&w.crew.length&&!w.earlier&&!w.surge)",
                    )
                ],
            )
        codes[label] = seal(target, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed slot test")
    return codes


def starts(adaptive=False):
    return [
        dict(q, holdMissile=hold)
        for q in start.questions("full")
        if q["level"] == 1
        for hold in (("last",) if adaptive else (False, True))
    ]


def decisions(home, rows):
    sheet = start.intel.sheet(home / "clock", 1, "full")
    queries = []
    for x in rows:
        q = x["q"]
        role, _ = start.intel.decisions(x, sheet)["regular"]
        require(x["won"] == (role != "lost"), "unconfirmed route")
        item = start.request("full", 1, q["grid"], q["seed"], role)
        queries.append(
            dict(
                review.ridge.ask({"q": item}, "standard"),
                edge=24,
                pursuit="relief",
                assist=True,
                report="relay",
                holdMissile=q["holdMissile"],
            )
        )
    return queries


def variants(x):
    if not x["contact"]:
        return
    w = review.v.wave(x)
    if not w.get("asked"):
        return
    key = "face" if x.get("first") else "d4"
    for j in (1, 2, 3, 4):
        if j != w["asked"]:
            yield dict(x["q"], **{key: j})


def branches(rows):
    qs = [q for x in rows for q in variants(x)]
    return {
        "first": [q for q in qs if "d4" in q],
        "next": [q for q in qs if "face" in q],
        "loss": [x["q"] for x in rows if review.road.eligible(x)],
    }


def run(home, work, post, n, step):
    require(step in ("road", "day", "adaptive"), "wrong arm")
    adaptive = step == "adaptive"
    out = work / ("adaptive" if adaptive else "reserve")
    codes = bind(home, work, out, post, adaptive)
    if step != "day":
        launch(out, out, "road", codes["road"], starts(adaptive), n)
        if not adaptive:
            return
    probes = load(out, "road")
    data = launch(out, out, "day", codes["day"], decisions(home, probes), n)
    for key, qs in branches(data).items():
        if qs:
            launch(out, out, key, codes[key], qs, n)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5]
    )
