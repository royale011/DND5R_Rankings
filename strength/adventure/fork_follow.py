"""Replay only actually disturbed H3 rolls, unpaid care windows, and failed exits."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_runs as f
from . import responder_shelter as cover
from . import responder_verify as v
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def calm(x):
    if not x["exit"] or x["exit"]["stop"] is not None:
        return False
    o = v.op(x)
    w = v.wave(x)
    t = o["end"]
    return (
        not any(e["hp"] for e in t["enemies"])
        and not any(e["hp"] and e["free"] for e in o["pack"]["end"])
        and not any(k[1] == "threshold" and k[2] for k in w["end"])
        and any(e["hp"] for e in t["players"])
        and all(e["stable"] or e["hp"] for e in t["players"])
    )


def build(files):
    f.patch(files)
    f.change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "return {q,rankEligible:",
                "return {q,firstWest:trip.firstWest??null,withdraw:trip.cover??null,rankEligible:",
            )
        ],
    )
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "        if(note.held!==null&&up().some(k=>board.atPost(spot(k))))endNow('controlled');",
                """        if(frame.boundary.kind==='round-end'&&rd===limit&&squad().length===crew.length&&
            !squad().every(k=>able(hero(k)))&&up().length>0)endNow('tend');
        else if(note.held!==null&&up().some(k=>board.atPost(spot(k))))endNow('controlled');""",
            )
        ],
    )


def versions(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    target = out / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(root / "reserve", "links").items():
        parent = root / "reserve" / "programs" / h
        verify_bundle(parent, h)
        plus = cover.build(parent, target)
        files = opened(target / plus)
        build(files)
        codes[key] = seal(target, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed protocol")
    return codes


def name(g):
    return "-".join(map(str, g))


def selection(rows, phase):
    if phase == "care":
        return [dict(x["q"]) for x in rows if calm(x) or cover.eligible(x)]
    require(phase == "faces", "unknown phase")
    return [
        dict(x["q"], d4=i)
        for x in rows
        if x["contact"] and v.wave(x)["asked"]
        for i in range(1, 5)
        if i != v.wave(x)["asked"]
    ]


def launch(out, tag, code, qs, n):
    folder = out / "programs" / code
    verify_bundle(folder, code)
    if not (out / (tag + ".gz")).exists():
        parts = []
        for i in range(0, len(qs), 60):
            name = tag + "-b" + str(i)
            sub = qs[i : i + 60]
            if not (out / (name + ".gz")).exists():
                record(out, name, f.engine.run_block(folder, sub, n))
            parts += load(out, name)
        record(out, tag, parts)
    data = load(out, tag)
    require([x["q"] for x in data] == qs, "wrong cohort " + tag)
    verify_bundle(folder, code)
    if data:
        print(
            tag,
            len(data),
            sum(bool(x.get("withdraw")) for x in data),
            sum(x["delivered"] for x in data),
            digest(data),
            flush=True,
        )
    return data


def run(root, home, n, arms):
    out = home / "care"
    require(1 <= n <= 16 and set(arms) <= set(f.ROUTES), "invalid cohort")
    versions0 = versions(root, out)
    for g in f.groups():
        a, _c, s, l = g
        if arms and a not in arms:
            continue
        tag = name(g)
        rows = load(home / "route", tag)
        for phase in ("care", "faces"):
            qs = selection(rows, phase)
            launch(
                out,
                phase + "-" + tag,
                versions0[
                    ("aid" if phase == "care" else "faces") + "-" + ("main" if s == "full" else str(l))
                ],
                qs,
                n,
            )


def events(home, g):
    tag = name(g)
    orig = load(home / "route", tag)
    rest = load(home / "care", "care-" + tag)
    more = load(home / "care", "faces-" + tag)
    patch = {v.address(x): x for x in rest}
    return [patch.get(v.address(x), x) for x in orig] + more


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
