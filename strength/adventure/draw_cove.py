"""2D encounter comparison in the full replication cohort, including both distance rules."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import contest_edition as source
from . import contest_recovery as follow
from . import contest_reference as ref
from . import contest_report as parent
from . import contest_trials as trial
from . import grid_policy
from . import stone_days as engine
from .aid_edition import seal
from .cove_eye_edition import install
from .draw_trials import keep
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle


def plans(control):
    return ref.plan(True) if control else follow.plan()


def variants():
    for control, continued, mode in product(
        (False, True), (False, True), grid_policy.MODES
    ):
        subj = trial.REF if control else trial.WIZARD
        base = source.get(subj, mode)
        label = f"{mode}-{int(control)}-{int(continued)}"
        yield label, base, control, continued, plans(control)


def address(base, control, continued):
    index = json.loads((parent.PUBLIC / "inputs.json").read_bytes())
    if control:
        (packet,) = [
            g
            for g in index["substitute"]["groups"]
            if g["mode"] == base["mode"] and g["watch"] == continued
        ]
        area = "reference"
    elif continued:
        (packet,) = [g for g in index["late"]["groups"] if g["mode"] == base["mode"]]
        area = "extra"
    else:
        (packet,) = [
            g for g in index["base"]["groups"] if g["parent"] == base["edition"]
        ]
        area = "release"
    require(digest(packet["manifest"]) == packet["edition"], "different parent")
    return area, packet


def child(source_dir, work, base, control, continued):
    area, packet = address(base, control, continued)
    uid = base["native"]
    clone(source_dir / "release", work, uid)
    body = source.reach_edition.load(source_dir / area / packet["edition"])
    require(
        {n: sha(v) for n, v in body.items()} == packet["manifest"]
        and body["contest_rounds.mjs"] == (HERE / "contest_rounds.mjs").read_bytes(),
        "unexpected combat parent",
    )
    bind(body)
    return seal(work, body)


def bind(body):
    body["draw_strike.mjs"] = (HERE / "draw_strike.mjs").read_bytes()
    body["contest_rounds.mjs"] = (
        b"import {sequence} from './draw_strike.mjs';\n" + body["contest_rounds.mjs"]
    )
    install(
        body,
        "contest_rounds.mjs",
        [
            ("const tape = [],", "const individual = sequence();\n  const tape = [],"),
            (
                "const rs = dice(u.id + '/' + name + '/attack', bias",
                """const address=individual(round,owner,u.id,name,v.id);
    const rs = dice(address(u.id + '/' + name + '/attack'), bias""",
            ),
            ("roll('static', 6)", "roll(address('static'), 6)"),
            (
                "dice(u.id + '/' + name + '/damage', number",
                "dice(address(u.id + '/' + name + '/damage'), number",
            ),
            ("dice('acid', mult, 8)", "dice(address('acid'), mult, 8)"),
        ],
    )


def program(work, source_dir, workers):
    require(
        not work.is_relative_to(ROOT) and not work.is_relative_to(source_dir),
        "isolated child required",
    )
    work.mkdir(parents=True, exist_ok=True)
    results = []
    for label, base, control, continued, jobs in variants():
        folder = child(source_dir, work, base, control, continued)
        print(label, folder.name, flush=True)
        rows = []
        for i in range(0, len(jobs), 32):
            batch = jobs[i : i + 32]
            dest = work / f"{label}-{i}.json"
            if not dest.exists():
                items = engine.jobs(
                    [*engine.NODE, str(folder / "contest_observer.mjs")],
                    batch,
                    workers,
                    1,
                )
                keep(dest, encode([folder.name, digest(batch), items]))
            version, requested, current = json.loads(dest.read_bytes())
            require(
                version == folder.name
                and requested == digest(batch)
                and len(current) == len(batch),
                "different request",
            )
            rows.extend(current)
        verify_bundle(folder, folder.name)
        results.append([label, folder.name, digest(rows)])
    keep(work / "receipts.json", encode(results))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parent", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    program(o.work.resolve(), o.parent.resolve(), o.workers)
