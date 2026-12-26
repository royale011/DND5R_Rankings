"""A fixed-team comparison with one priced encounter decision and one sight control."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import cavern_trial as druid
from . import harbour_trials as rescue
from . import signal_ledger as frames
from . import tabletop_cases as source
from . import tabletop_edition as bard
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = rescue.PUBLIC.with_name("recognition-20261217")
NAMES = ("reach_scene.mjs", "treasury_return.mjs", "cove_west_run.mjs")
PARENT = HERE / "recognition_parent.json"
STARTS = HERE / "recognition_starts.json"
STRIDE = 32
CASES = (("hand", "obvious"), ("walk", "compare"), ("walk", "obvious"))


def export(first, second):
    return frames.block(
        [
            encode({f: (folder / f).read_text() for f in NAMES})
            for folder in (first, second)
        ]
    )


def apply(files, kind):
    files["recognition_rule.mjs"] = (HERE / "recognition_rule.mjs").read_bytes()
    snippet = (HERE / "recognition_scene.js.inc").read_text()
    install(
        files,
        "reach_scene.mjs",
        [
            (
                "import {sample}",
                "import {identify} from './recognition_rule.mjs';\nimport {clear as visibleStone} from './dens_board.mjs';\nimport {sample}",
            ),
            ("  const assess = h.action(", snippet + "\n  const assess = h.action("),
            (
                "free(o.actorId) && !discovery ?",
                "free(o.actorId) && !discovery && evidence(o.actorId).decision==='compare' ?",
            ),
            (
                "          finding: name,",
                "          finding: name,proof:evidence(ctx.actorId),",
            ),
            (
                "adapters: [specimen.action,assess,",
                "adapters: [visible,specimen.action,assess,",
            ),
        ],
    )
    install(
        files,
        "treasury_return.mjs",
        [
            (
                "  assert.ok(once(bard, 'inspect-hoard'));",
                """  if(policy.appearance==='obvious'){
    s.session.schedule({at:s.session.now,adapterId:'recognize-sapphire',who:bard,sourceRef:'project:2D-assess-loot'});
    s.session.advanceTo(s.session.now);
  }else assert.ok(once(bard, 'inspect-hoard'));""",
            ),
            (
                "    s.session.advanceTo(s.session.nextOwnTurnAt(bard));",
                "    s.session.advanceTo(Math.max(s.session.now,s.session.nextOwnTurnAt(bard)));",
            ),
        ],
    )
    if kind == "scout":
        install(
            files,
            "cove_west_run.mjs",
            [
                (
                    "visit=last.stage==='hand-contact'?complete(",
                    "visit=['hand-contact','guide-contact','entry-contact'].includes(last.stage)?complete(",
                )
            ],
        )
    return files


def manifests():
    scout = {}
    first, second = frames.values(PARENT.read_bytes())

    def build(before, raw, kind):
        files = {n: v.encode() for n, v in raw.items()}
        require(
            set(files) == set(NAMES)
            and all(sha(b) == before[n] for n, b in files.items()),
            "wrong source",
        )
        return digest(before), digest(
            {**before, **{n: sha(b) for n, b in apply(files, kind).items()}}
        )

    old = druid.edition.prior()
    for m, _, native, uid, _ in druid.edition.info():
        before = rescue.manifest(druid.edition.manifest(old[uid]), "corner")
        scout[m, "scout"] = (native, *build(before, first, "scout"))
    parents = source.parent()["programs"]
    for m, uid, native, _ in source.schedule("bard"):
        before = bard.manifest(parents[uid], "bard")
        scout[m, "bard"] = (native, *build(before, second, "bard"))
    return scout


def version(j, kind, route, appearance):
    require(
        (route, appearance) in CASES or (route, appearance) == ("hand", "compare"),
        "unknown choice",
    )
    if kind == "scout":
        before = druid.variant(j, "ordinary")
        before[-1]["world"]["situation"]["rendezvous"] = "corner"
    else:
        before = deepcopy(j)
    q = before[-1]
    require(
        q["world"]["situation"]["object"] == "loose" and q["policy"]["inspect"],
        "different hoard",
    )
    q["policy"].update(retrieval=route, appearance=appearance)
    q["world"]["situation"]["appearance"] = appearance
    return before


def schedule(pilot=False):
    versions = manifests()
    selected = {tuple(k) for k in json.loads(STARTS.read_bytes())}
    for kind in ("scout", "bard"):
        for m, _, native, g in source.schedule(kind):
            required, uid, new = versions[m, kind]
            require(required == native, "unexpected party source")
            jobs = []
            for j in g:
                key = source.identity(m, j)
                if key not in selected:
                    continue
                selected.remove(key)
                if pilot and len(jobs) >= 12:
                    continue
                for route, appearance in CASES:
                    jobs.append(
                        ((*key, route, appearance), version(j, kind, route, appearance))
                    )
            yield kind, m, native, uid, new, jobs
    require(not selected, "unknown entrant")


def run(ordinary, substitute, out, workers, pilot=False):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(ordinary)
        and not out.is_relative_to(substitute)
        and not (out / "complete.json").exists(),
        "external fresh output only",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, g in schedule(pilot):
        src = ordinary if kind == "scout" else substitute
        druid.clone(src, out, native)
        manifest = verify_bundle(src / uid, uid)
        app = seal(
            out, apply({k: (src / uid / k).read_bytes() for k in manifest}, kind)
        )
        require(app.name == new, "engine drift")
        pages = []
        for i in range(0, len(g), STRIDE):
            batch = g[i : i + STRIDE]
            path = out / f"{new}-{i}.json"
            qs = [j[-1] for _, j in batch]
            if not path.exists():
                rs = druid.jobs(app, qs, workers)
                write(path, encode([digest(qs), digest(rs), rs]))
            a, b, r = json.loads(path.read_bytes())
            require(
                len(r) == len(batch) and a == digest(qs) and b == digest(r),
                "changed page",
            )
            pages.append([a, b])
            print(kind, m, i + len(r), len(g), flush=True)
        verify_bundle(app, new)
        heads.append([kind, m, native, uid, new, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("ordinary", "substitute", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(
        a.ordinary.resolve(),
        a.substitute.resolve(),
        a.out.resolve(),
        a.workers,
        a.pilot,
    )
