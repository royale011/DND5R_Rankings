"""The defender's tie and the party's standing order are independent inputs."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_news as news
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EDITS = ("vigil_path.mjs", "vigil_response.mjs", "vigil_relay.mjs")
NEW = ()
ARMS = {
    "west": (False, "west"),
    "other-east": (True, "east"),
    "other-west": (True, "west"),
    "other-share": (True, "shared"),
}


def build(src, out, uid, native):
    clone(src, out, native)
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    install(
        files,
        "vigil_path.mjs",
        [
            ("dragon, foes, goal) {", "dragon, foes, goal, reverse=false) {"),
            ("a.p[0] - b.p[0] ||", "(reverse?b.p[0]-a.p[0]:a.p[0]-b.p[0]) ||"),
        ],
    )
    install(
        files,
        "vigil_response.mjs",
        [
            (
                "b.boss, b.foes, plan.goal);",
                "b.boss,b.foes,plan.goal,situation.otherSide);",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "inside ? passenger(rule,to,clock(),ready.sight.message) :",
                """inside ? (h.situation.arrival==='west'&&to===pile?[places[pile][0],[145,110,0]]:
        passenger(rule,to,clock(),ready.sight.message)) :""",
            )
        ],
    )
    return seal(out, files)


def schedule():
    # This list was sealed before measuring the new sensor. It represents
    # the prior withdrawal opportunity, not later success.
    eligible = json.loads(HERE.joinpath("grasp_adjacent.json").read_bytes())
    for m, uid, native, rows in news.schedule():
        jobs = []
        for companion, arm, q in rows:
            if arm != "silent" or [m, "Wizard", q["world"]["seed"]] not in eligible:
                continue
            for label, (flip, rule) in ARMS.items():
                request = deepcopy(q)
                request["world"]["situation"].update(
                    otherSide=flip,
                    arrival=rule,
                    news="share" if rule == "shared" else "silent",
                )
                jobs.append((companion, label, request))
        yield m, uid, native, jobs


def protocol():
    return {
        "base": news.protocol(),
        "source": sha((HERE / "dens_mirror.py").read_bytes()),
        "eligible": sha((HERE / "grasp_adjacent.json").read_bytes()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.exists(),
        "new external work",
    )
    tag, heads = json.loads((src / "complete.json").read_bytes())
    require(tag == digest(news.protocol()), "parent")
    out.mkdir(parents=True)
    spec = protocol()
    write(out / "plan.json", encode(spec))
    reports = []
    for (m, uid, native, jobs), (mode, prior, parent, _) in zip(
        schedule(), heads, strict=True
    ):
        require(m == mode and uid == prior, "different program")
        program = build(src, out, parent, native)
        pairs = []
        for i in range(0, len(jobs), 40):
            part = [q for _, _, q in jobs[i : i + 40]]
            rows = news.repair.edge.io.jobs(program, part, workers)
            stamp = [digest(part), digest(rows)]
            write(out / f"{program.name}-{i}.json", encode([*stamp, rows]))
            pairs.append(stamp)
            print(m, i + len(part), len(jobs), flush=True)
        verify_bundle(program, program.name)
        reports.append([m, parent, program.name, pairs])
    write(out / "complete.json", encode([digest(spec), reports]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
