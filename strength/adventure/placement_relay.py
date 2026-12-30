"""Recover the physical dropped object while carrying or reviving a real ally."""

import argparse
import json
from pathlib import Path

from . import placement_edition as ed
from . import placement_exit as parent
from . import placement_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha, write
from .validation import digest, encode, verify_bundle

STARTS = HERE / "placement_drops.json"
ORIGINAL = HERE / "placement_assist.json"


def branch(r):
    escape = r.get("escape")
    return bool(escape and not escape["hp"])


def select(root):
    keys = []
    for _, _, _, _, uid, jobs in parent.schedule():
        for i in range(0, len(jobs), trial.STRIDE):
            rs = json.loads((root / "exit" / f"{uid}-{i}.json").read_bytes())
            group = jobs[i : i + trial.STRIDE]
            require(
                rs[0] == digest([j[-1] for _, j in group]) and rs[1] == digest(rs[2]),
                "replaced flight",
            )
            keys.extend(k for (k, _), r in zip(group, rs[2], strict=True) if branch(r))
    return encode(sorted(keys))


def adapt(files, tag="relay"):
    install(
        files,
        "storm.mjs",
        [("'vigil-lift','haul-pick'", "'vigil-lift','haul-pick','recover-gem'")],
    )
    install(
        files,
        "signal_party.mjs",
        [
            (
                "  const feet = h.action(",
                (HERE / "placement_custody.js.inc").read_text()
                + "\n  const feet = h.action(",
            ),
            ("    adapters: [magic,", "    adapters: [collect,magic,"),
            (
                "      if (seen || drag || healed || withdrawn) approach = false;",
                """      if (known!==null && !patient.hp && !patient.dead && !drag) {
        const stow=v.attempts.find(x=>x.adapterId==='stow'&&x.item===R+'-crowbar'&&x.channel==='free');
        if(stow)return stow;
      }
      if(find(v,collect.id))return find(v,collect.id);
      if (seen || drag || healed || withdrawn) approach = false;""",
            ),
            (
                "      if (prone) return v.attempts.find((d) => d.adapterId === start.id);",
                """      if (prone) return v.attempts.find((d) => d.adapterId === start.id);
      const recovered=v.attempts.find(o=>o.adapterId===collect.id);
      if(recovered)return recovered;""",
            ),
        ],
    )
    if tag == "ready":
        install(
            files,
            "signal_party.mjs",
            [
                (
                    "if (known!==null && !patient.hp && !patient.dead && !drag) {",
                    "if (approach && !drag) {",
                )
            ],
        )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const ids=['wizard','cleric','warlock','rogue'];",
                "  const crewIds=['wizard','cleric','warlock','rogue'];",
            ),
            (
                "  const before=cargo();",
                """  const before=cargo();
  const escort=rescue?.status==='safe' && rescue.people[0].stable && !rescue.people[0].dead &&
      !end[0].hp && end.every(x=>x.where==='cove') && end.slice(1).every(x=>x.hp>0) &&
      carrier==='cleric' && pos(firstStone).holder==='rogue';
  const ids=escort?['cleric','rogue']:crewIds;""",
            ),
            (
                "&&end.every(x=>x.where==='cove'&&x.hp>0)",
                "&&(escort||end.every(x=>x.where==='cove'&&x.hp>0))",
            ),
            (
                "e.changes.filter(x=>ids.includes(x.id)",
                "e.changes.filter(x=>crewIds.includes(x.id)",
            ),
            (
                "carrierTest:{plan:",
                "carrierTest:{escort,travellers:depart?ids:[],plan:",
            ),
        ],
    )
    return files


def schedule(pilot=False, tag="relay"):
    selected = set(map(tuple, json.loads(STARTS.read_bytes())))
    (more,) = ed.store.values(ORIGINAL.read_bytes())
    for group, m, native, uid, engine, items in parent.schedule():
        files = {k: v.encode() for k, v in more["files"].items()}
        manifest = more["index"][group + "/" + m]
        require(
            digest(manifest) == engine
            and all(sha(v) == manifest[n] for n, v in files.items()),
            "new drop procedure",
        )
        new = digest({**manifest, **{n: sha(v) for n, v in adapt(files, tag).items()}})
        batch = []
        for k, j in items:
            if k not in selected:
                continue
            selected.remove(k)
            if pilot and len(batch) >= 6:
                continue
            batch.append(((*k, tag), j))
        if batch:
            yield group, m, native, engine, new, batch
    require(not selected, "unknown handoff")


def run(source, out, workers, pilot, tag="relay"):
    require(
        not out.is_relative_to(trial.ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external fresh output only",
    )
    heads = []
    out.mkdir(exist_ok=True, parents=True)
    for group, m, native, uid, new, jobs in schedule(pilot, tag):
        trial.previous.survey.druid.clone(source, out, native)
        original = verify_bundle(source / uid, uid)
        app = trial.previous.survey.seal(
            out, adapt({n: (source / uid / n).read_bytes() for n in original}, tag)
        )
        require(app.name == new, "changed source")
        pages = []
        for i in range(0, len(jobs), trial.STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + trial.STRIDE]]
            file = out / f"{new}-{i}.json"
            if not file.exists():
                rs = trial.previous.survey.druid.jobs(app, qs, workers)
                write(file, encode([digest(qs), digest(rs), rs]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(qs) == len(rs),
                "changed page",
            )
            pages.append([a, b])
            print(group, m, i + len(qs), len(jobs), flush=True)
        heads.append([group, m, native, uid, new, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--tag", choices=("ready", "relay"), default="relay")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot, a.tag)
