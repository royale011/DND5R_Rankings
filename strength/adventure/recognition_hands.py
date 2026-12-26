"""Repeat the paid inspection with a humanoid pickup and a second shape."""

import argparse
import json
from pathlib import Path

from . import courier_replay as flight
from . import recognition_trials as survey
from . import signal_ledger as frames
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NAMES = ("wing_form.mjs", "wing_flight.mjs", "cavern_contact.mjs")
PARENT = HERE / "recognition_shape.json"


def export(src):
    return frames.block([encode({k: (src / k).read_text() for k in NAMES})])


def grip(files):
    # The traveller reserves the last use before setting out. If an earlier
    # renewal consumed this turn's bonus, wait through actual hostile turns.
    install(
        files,
        "cavern_contact.mjs",
        [
            (
                "const choice = decide(view, options);",
                """const choice = {...decide(view, options)};
    if (choice.renew && actor.wild <= 1 && !view.homeward) choice.renew=false;""",
            ),
        ],
    )
    install(
        files,
        "wing_form.mjs",
        [
            (
                "at(W) === 'cove' && active()",
                "['cove','B13-hoard'].includes(at(W)) && active()",
            ),
            (
                "||!channelFree(W,ch)||a.temp||",
                "||!channelFree(W,ch)||(a.temp&&(state.on||at(W)!=='B13-hoard'))||",
            ),
            (
                "if(state&&!state.on)leaseFor(W).movement=60;",
                """if(state&&!state.on){
        if(at(W)==='B13-hoard')assert.ok(leaseFor(W).moved===0&&!h.held.get(W).includes('B13-gem'));
        leaseFor(W).movement=60;
      }""",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "while(!reason&&form.active()&&++k<=9)",
                "while(!reason&&(form.active()||haul.handling())&&++k<=11)",
            ),
            (
                "const choice=mind.act(v);",
                "if(haul.handling())return haul.choose(v,join);\n            const choice=mind.act(v);",
            ),
            ("if(a.hp&&form.active()&&i!==45)", "if(a.hp&&i!==45)"),
        ],
    )
    install(
        files,
        "courier_room.mjs",
        [
            ("(!high() || landed) &&", "landed && !high() &&"),
            (
                "if (actor.hp || holder(stone) !== id) return;",
                "if (actor.hp || holder(stone) !== id || !h.held.get(id).includes(stone)) return;",
            ),
            (
                "    if (depth === 6 && high() &&",
                """    if (landed && depth === 6) {
      if (direction === 1 && high()) return find(v,'wing-revert');
      if (direction === -1 && !high()) {
        if (h.held.get(id).includes(stone)) return v.attempts.find(a=>a.adapterId==='stow'&&a.item===stone);
        return find(v,'wing-shift');
      }
    }
    if (depth === 6 && high() &&""",
            ),
            (
                "    started: () => !!room,",
                "    handling: () => landed && depth===6 && !completed,\n    started: () => !!room,",
            ),
            (
                "seen: room.eyes(room.boss, pc),",
                "seen: room.eyes(room.boss, pc),\n        shape: high(), wild: actor.wild, held: h.held.get(id).includes(stone),",
            ),
        ],
    )
    return files


def observe(files):
    files["recognition_damage.mjs"] = (HERE / "recognition_damage.mjs").read_bytes()
    install(
        files,
        "cavern_contact.mjs",
        [
            (
                "import { decide, speak }",
                "import {losses} from './recognition_damage.mjs';\nimport { decide, speak }",
            ),
            ("  const records = [];", "  const records = [], damage=losses();"),
            (
                "const choice = decide(view, options);",
                "const choice = damage.evaluate(view,options,decide);",
            ),
            ("    adapters: [climb, cry],", "    damage,adapters: [climb, cry],"),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "         haul.opposition(s,join,i,pointAt(i,true),()=>watch.act(i,k));",
                """         const beforeOpposition=a.hp+a.temp;
         const inside=haul.started();
         haul.opposition(s,join,i,pointAt(i,true),()=>watch.act(i,k));
         if(inside)mind.damage.observe(beforeOpposition,a.hp+a.temp);""",
            )
        ],
    )
    return files


def schedule(pilot=False, damage=False):
    (original,) = frames.values(PARENT.read_bytes())
    prior = flight.flight.prior.edition
    initial = prior.prior()
    for (m, native, _, _, batch), (mode, _, _, name, _) in zip(
        flight.flight.schedule(), prior.info(), strict=True
    ):
        parent = flight.limit.manifest(
            flight.edition.manifest(prior.manifest(initial[name]))
        )
        files = {k: v.encode() for k, v in original.items()}
        files["courier_room.mjs"] = (HERE / "courier_room.mjs").read_bytes()
        require(
            mode == m
            and set(original) == set(NAMES)
            and all(sha(b) == parent[k] for k, b in files.items()),
            "different chamber",
        )
        transform = observe if damage else grip
        new = digest({**parent, **{k: sha(b) for k, b in transform(files).items()}})
        jobs = [(k, j) for k, j in batch if k[-1] == "search"]
        yield (
            "damage" if damage else "hands",
            m,
            native,
            digest(parent),
            new,
            jobs[::31] if pilot else jobs,
        )


def run(source, out, workers, pilot=False, damage=False):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "fresh output",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, jobs in schedule(pilot, damage):
        survey.druid.clone(source, out, native)
        base = verify_bundle(source / uid, uid)
        transform = observe if damage else grip
        app = survey.seal(
            out, transform({k: (source / uid / k).read_bytes() for k in base})
        )
        require(app.name == new, "source changed")
        pages = []
        for i in range(0, len(jobs), survey.STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + survey.STRIDE]]
            file = out / f"{new}-{i}.json"
            if not file.exists():
                results = survey.druid.jobs(app, qs, workers)
                write(file, encode([digest(qs), digest(results), results]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(qs) == len(rs),
                "changed pilot",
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
    p.add_argument("--damage", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot, a.damage)
