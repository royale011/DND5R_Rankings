"""Repeat just the affected openings from the start. Preserve even the failed suffixes for audit."""

import argparse
import json
from pathlib import Path

from . import signal_edition as edition
from . import signal_roster as roster
from . import signal_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
NEW = (*edition.NEW, "signal_reset.mjs")
EDITS = (*edition.EDITS, "perch_day.mjs", "cove_west.mjs")
IDS = HERE / "signal_restore.json"


def needed(r):
    team = r["final"]
    z = r["rescue"]
    clue = r["later"] or r["escape"] or r["route"]
    return bool(
        clue
        and ((clue.get("picture") or {}).get("report") or {}).get("bearing")
        and team[2]["role"] == "Bard"
        and all(q["hp"] > 0 and q["where"] == "cove" for q in team)
        and (
            team[2]["con"] != "Invisibility"
            or z
            and any(x["op"] == "veil" for x in z["aid"]["bark"])
        )
    )


def schedule(src):
    selection = json.loads(IDS.read_bytes())
    for name, mod in [("rescue", trials), ("roster", roster)]:
        for m, uid, native, group in mod.schedule(src):
            tasks = []
            for tag, grid, offset, seed in selection:
                if (tag, grid) != (name, m):
                    continue
                require(group[offset][-1]["world"]["seed"] == seed, "unmatched target")
                tasks.append(group[offset])
            if tasks:
                yield m, uid, native, tasks


def protocol():
    return {
        "base": digest(roster.protocol()),
        "files": {
            k: sha((HERE / k).read_bytes())
            for k in ("signal_reset.mjs", "signal_restore.py", IDS.name)
        },
    }


def build(src, uid, out):
    parent = edition.build(src, uid, out)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    files["signal_reset.mjs"] = (HERE / "signal_reset.mjs").read_bytes()
    install(
        files,
        "cove_west.mjs",
        [
            (
                "  const options = (o) =>",
                """  const renew=o=>mode.veil&&veil&&W==='warlock'&&spell==='Invisibility'&&o.actorId===W&&
    at(W)==='trail-65'&&at(G)===at(W)&&able(W)&&able(G)&&leaseFor(W)&&channelFree(W,'main');
  const options = (o) => renew(o)?price(W):""",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import {complete}",
                "import {reset} from './signal_reset.mjs';\nimport {complete}",
            ),
            (
                "    const next=afterFirst(s,result,world,policy);",
                "    const renewal=reset(s,world.seed);const next={...afterFirst(s,result,world,policy),renewal};",
            ),
        ],
    )
    install(
        files,
        "perch_day.mjs",
        [
            (
                "settings.expiry = prior.log.veil.until;",
                "settings.expiry = s.west.report().veil.until;",
            )
        ],
    )
    return seal(out, files)


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule(src):
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
