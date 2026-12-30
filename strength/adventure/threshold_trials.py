"""Same paid B12 approach. The traveller can stop once without moving in initiative."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import recognition_hands as basis
from . import recognition_trials as survey
from . import signal_ledger as frames
from . import threshold_extension as extension
from . import threshold_pairing as pairing
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = survey.PUBLIC.with_name("threshold-20261217")
MODES = ("wait", "dodge")
STRIDE = 32


def adapt(files):
    files["threshold_choice.mjs"] = (HERE / "threshold_choice.mjs").read_bytes()
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {chamber}",
                "import {approach as approachGate,defence} from './threshold_choice.mjs';\nimport {chamber}",
            ),
            (
                "  function enter(){",
                (HERE / "threshold_flight.js.inc").read_text()
                + "\n  function enter(){",
            ),
            ("&&++k<=9", "&&++k<=10"),
            (
                "            const choice=mind.act(v);",
                """            if(stopAt && stopAt.at<clock() && !stopAt.resumed){
              stopAt.resumed={at:clock(),turn:lease().token,moved:lease().moved,speed:lease().movement,
                main:h.channelFree(W,'main'),hp:a.hp,temp:a.temp,wild:a.wild};
              assert.ok(!defence(stopAt.token && stopAt,{ownTurn:lease().token,speed:lease().movement,save:'dex'}).dexterity);
            }
            const choice=mind.act(v);""",
            ),
            (
                "            if(haul.inside())return haul.choose(v,join);",
                """            const pause=stepAside(v,k);
            if(pause)return pause===true?undefined:pause;
            if(haul.inside())return haul.choose(v,join);""",
            ),
            ("deep:mind.read(),contact:", "pause:stopAt,deep:mind.read(),contact:"),
            ("adapters: [...haul.adapters", "adapters: [brace,...haul.adapters"),
        ],
    )
    return files


def transform(files, tag):
    if tag == "foot":
        from .threshold_foot import adapt as walk

        return walk(files)
    core = adapt(files)
    if tag == "gate":
        return core
    other = extension.add(core)
    other["threshold_slam.mjs"] = (HERE / "threshold_slam.mjs").read_bytes()
    install(
        other,
        "wing_watch.mjs",
        [
            (
                "import assert from",
                "import {multiattack} from './threshold_slam.mjs';\nimport assert from",
            ),
            (
                "else assert.ok(!sees(k, p, 10), 'unresolved melee');",
                """else if(sees(k,p,10)){
        assert.ok(i>=18&&i<=35&&round>2&&form.active());
        row.melee=multiattack({actor:a,form,random,world,tag,point:p,origin:g.cell,canSee:sees(k,p)});
      }""",
            ),
        ],
    )
    if tag == "center":
        return extension.middle(other)
    if tag == "press":
        from .threshold_pursuit import attach

        return attach(other)
    return pairing.align(other) if tag == "aligned" else other


def schedule(pilot=False, tag="gate"):
    if tag == "foot":
        from .threshold_foot import schedule as walk_cases

        yield from walk_cases(pilot)
        return
    require(tag in ("gate", *extension.SITUATIONS), "unknown experiment")
    selected = pairing.selected() if tag == "aligned" and not pilot else None
    if tag == "press":
        from .threshold_pursuit import selected as planned

        selected, paths = planned()
    (original,) = frames.values(basis.PARENT.read_bytes())
    prior = basis.flight.flight.prior.edition
    initial = prior.prior()
    for (kind, m, native, _, old, group), (mode, _, _, u, _) in zip(
        basis.schedule(damage=True), prior.info(), strict=True
    ):
        base = basis.flight.limit.manifest(
            basis.flight.edition.manifest(prior.manifest(initial[u]))
        )
        parent = basis.observe({n: s.encode() for n, s in original.items()})
        parent["courier_room.mjs"] = (HERE / "courier_room.mjs").read_bytes()
        previous = {**base, **{k: sha(v) for k, v in parent.items()}}
        if tag != "gate":
            parent["wing_watch.mjs"] = pairing.watch(previous)
        require(m == mode and digest(previous) == old, "unmatched chamber")
        new = digest(
            {**previous, **{k: sha(v) for k, v in transform(parent, tag).items()}}
        )
        jobs = []
        if tag in ("alarm", "center"):
            # Four preselected ordinals in each successive block of 32.
            group = [(key, j) for key, j in group if (key[4] - 1) % 8 == 0]
        if pilot:
            group = group[:1]
        for key, j in group:
            for order in MODES if tag == "gate" else extension.SITUATIONS[tag]:
                if selected is not None:
                    start = (*key[:-1], order)
                    if start not in selected:
                        continue
                    selected.remove(start)
                q = deepcopy(j)
                q[-1]["world"]["situation"]["threshold"] = order
                if tag == "press":
                    q[-1]["world"]["situation"]["intercepts"] = paths
                jobs.append(((*key[:-1], order), q))
        yield tag, m, native, old, new, jobs
    require(not selected, "unknown coupled opening")


def run(source, out, workers, pilot=False, tag="gate"):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external output",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, jobs in schedule(pilot, tag):
        survey.druid.clone(source, out, native)
        base = verify_bundle(source / uid, uid)
        app = survey.seal(
            out, transform({k: (source / uid / k).read_bytes() for k in base}, tag)
        )
        require(app.name == new, "changed traveller")
        pages = []
        for i in range(0, len(jobs), STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + STRIDE]]
            file = out / f"{new}-{i}.json"
            if not file.exists():
                results = survey.druid.jobs(app, qs, workers)
                write(file, encode([digest(qs), digest(results), results]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(qs) == len(rs),
                "changed replay",
            )
            pages.append([a, b])
            print(m, i + len(qs), len(jobs), flush=True)
        verify_bundle(app, new)
        heads.append([kind, m, native, uid, new, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument(
        "--tag", choices=("gate", "foot", *extension.SITUATIONS), default="gate"
    )
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot, a.tag)
