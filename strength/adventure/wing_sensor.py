"""Same returned Guide, same real spellbook window, no free visual packet."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_muster as roster
from . import wing_trials as bard
from .aid_edition import seal
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 32
EDITS = ("storm.json", "storm.mjs", "own-turn-binding.mjs")


def build(src, parent, other, new, out):
    files = {
        k: (src / parent / k).read_bytes() for k in verify_bundle(src / parent, parent)
    }
    orig = json.loads(files["storm.json"])
    cfg = json.loads((other / "storm.json").read_bytes())
    require(
        cfg["native"] == new
        and orig["partners"] == cfg["partners"]
        and orig["guide"] == cfg["guide"]
        and orig["guard"] == cfg["guard"]
        and "Wizard" + roster.staff.SUFFIX in cfg["subjects"],
        "wrong bindings",
    )
    for k in EDITS[1:]:
        require(orig["native"].encode() in files[k], "unknown runtime")
        files[k] = files[k].replace(orig["native"].encode(), new.encode())
    orig.update(native=new, subjects=cfg["subjects"], growth=cfg["growth"])
    files["storm.json"] = encode(orig)
    return seal(out, files)


def schedule():
    info = json.loads((bard.PRIOR / "inputs.json").read_bytes())["studies"]["news"][1]
    for (m, uid, native, cases), (mode, origin, code, _) in zip(
        bard.parent.news.schedule(), info, strict=True
    ):
        require(m == mode and origin == uid, "wrong memory study")
        group = []
        for seat, arm, q in cases:
            if seat != "wizard" or arm != "share":
                continue
            for role in ("Wizard", roster.staff.AU):
                req = deepcopy(q)
                req["world"]["subject"] = role + roster.staff.SUFFIX
                req["world"]["situation"]["grasp"]["style"] = "usual"
                group.append((role, "eye", req))
        yield m, code, native, group


def protocol():
    return {
        "party": digest(roster.protocol()),
        "source": sha((HERE / "wing_sensor.py").read_bytes()),
        "parent": digest(bard.parent.news.protocol()),
    }


def run(src, team, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.is_relative_to(team)
        and not (out / "complete.json").exists(),
        "external work only",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require(encode(spec) == (out / "plan.json").read_bytes(), "plan drift")
    stamp, parents = json.loads((team / "complete.json").read_bytes())
    require(stamp == digest(roster.protocol()), "changed crew")
    heads = []
    for (m, old, native, cases), (grid, _, actor, joined, engine, _) in zip(
        schedule(), parents, strict=True
    ):
        require(m == grid and actor == native, "different party")
        clone(team, out, joined)
        verify_bundle(team / engine, engine)
        prog = build(src, old, team / engine, joined, out)
        pins = []
        for i in range(0, len(cases), STRIDE):
            jobs = [q for _, _, q in cases[i : i + STRIDE]]
            dest = out / f"{prog.name}-{i}.json"
            if not dest.exists():
                results = bard.jobs(prog, jobs, workers)
                write(dest, encode([digest(jobs), digest(results), results]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                a == digest(jobs) and b == digest(rows) and len(jobs) == len(rows),
                "incomplete trip",
            )
            pins.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(prog, prog.name)
        heads.append([m, old, native, joined, engine, prog.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("team", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.team.resolve(), a.out.resolve(), a.workers)
