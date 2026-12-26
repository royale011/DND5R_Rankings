"""Prove a first recovery window, with the original creature, object, charges and pursuers."""

import argparse
import json
from copy import deepcopy

from . import bearing_follow, wing_staff
from . import cavern_fall as fate
from . import placement_edition as edition
from . import placement_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

STARTS = HERE / "placement_awake.json"
BACK = HERE / "placement_wake_parent.json"


def grant():
    data = wing_staff.party.document("5etools-src/data/class/class-druid.json")[1][
        "classFeature"
    ][28]
    require(
        (data["source"], data["name"], data["level"]) == ("XPHB", "Wild Resurgence", 5),
        "wrong source",
    )
    return wing_staff.party.source_ref(
        "5etools-src/data/class/class-druid.json", "/classFeature/28", data
    )


def verify_sources(native):
    packet = json.loads((native / "packet.json").read_bytes())["selections"]
    for identity in ("Druid", wing_staff.MOON):
        require(
            grant() in packet[identity + wing_staff.SUFFIX]["classFeatures"],
            "missing class access",
        )


def eligible(k, r, fire=False):
    q = r["route"]
    if q["outcome"] != "down" or r["rescue"]:
        return False
    return fate.review(k[0], r, fire)["condition"] == "awake"


def select(root):
    out = []
    for tag in ("air", "moon"):
        for _, _, _, _, uid, jobs in trial.schedule(tag=tag):
            for i in range(0, len(jobs), trial.STRIDE):
                batch = jobs[i : i + trial.STRIDE]
                a, b, rs = json.loads((root / tag / f"{uid}-{i}.json").read_bytes())
                require(
                    a == digest([j[-1] for _, j in batch]) and b == digest(rs),
                    "unverified first fall",
                )
                out.extend(
                    (*k, policy)
                    for (k, _), r in zip(batch, rs, strict=True)
                    for policy in ("quiet", "spores")
                    if eligible(k, r, policy == "spores")
                )
    return encode(sorted(out))


def adapt(files):
    # At most one actual self-rescue. Later falls keep their own dice.
    files["bearing_fall.mjs"] = bearing_follow.falls()
    install(files, "wing_watch.mjs", [("    act,", "    posts,act,")])
    install(
        files,
        "bearing_fall.mjs",
        [
            (
                "const original = structuredClone(sentries);",
                """const original = structuredClone(sentries);
    if(climb===10 && sentries.some(q=>q.cell[0]<=p[0]&&q.cell[0]+5>=p[0]&&q.cell[1]<=p[1]&&q.cell[1]+5>=p[1]))climb=15;""",
            ),
            ("from: [p[0], p[1], climb]", "from: [p[0], p[1], Math.min(10,climb)]"),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {chamber}",
                "import {aftermath} from './bearing_fall.mjs';\nimport {chamber}",
            ),
            (
                "  const exterior = approach(",
                """  const gem='B13-gem', aftermathRun=aftermath(h,form,watch,world);
  let second=null,recovered=null;
  const gather=h.action('retrieve-fallen',source,
    o=>o.actorId===W&&form.active()&&h.leaseFor(W)&&!recovered&&
         !h.holder(gem)&&h.at(gem)===at(W)&&h.freeHand(W)&&h.availableObject(W)&&h.load(W)+1<=22.5
         ?[{channel:'free',item:gem}]:[],
    ()=>({ok:true,apply:true,effects:[{kind:'custody',entityId:gem,at:at(W),fromHolder:null,toHolder:W}]}),
    ctx=>{h.held.get(W).push(gem);h.refresh();recovered=ctx.actionId;});
  const exterior = approach(""",
            ),
            (
                "        outcome,\n        before,",
                "        outcome,second,\n        before,",
            ),
            (
                "    if (!a.hp) return finish('down');\n    if (form.wizard) {",
                (HERE / "placement_raise.js.inc").read_text()
                + "\n    if (form.wizard) {",
            ),
            (
                "adapters: [...haul.adapters,",
                "adapters: [gather,...aftermathRun.adapters,...haul.adapters,",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [("'vigil-lift','haul-pick'", "'vigil-lift','haul-pick','retrieve-fallen'")],
    )
    from .placement_cover import apply

    return apply(files)


def schedule(pilot=False, tag="revive"):
    selected = set(map(tuple, json.loads(STARTS.read_bytes())))
    for group in ("air", "moon"):
        for _, m, native, uid, _, jobs in trial.schedule(tag=group):
            (old,) = edition.store.values(edition.PARENT.read_bytes())
            manifest, body = old["air/" + m]
            require(uid == digest(manifest), "wrong first flight")
            (more,) = edition.store.values(BACK.read_bytes())
            (post,) = edition.store.values((HERE / "placement_post.json").read_bytes())
            more["bearing_alarm.mjs"] = post["bearing_alarm.mjs"]
            files = {k: v.encode() for k, v in {**body, **more}.items()}
            require(
                all(sha(b) == manifest[n] for n, b in files.items()), "changed landing"
            )
            hashes = {
                **manifest,
                **{k: sha(v) for k, v in adapt(edition.adapt(files, group)).items()},
            }
            batch = []
            for k, j in jobs:
                for policy in ("quiet", "spores"):
                    key = (*k, policy)
                    if key not in selected:
                        continue
                    selected.remove(key)
                    if pilot and len(batch) >= 3:
                        continue
                    q = deepcopy(j)
                    q[-1]["world"]["situation"].update(
                        loss={"fire": policy == "spores", "saveFirst": False},
                        resurgence=grant()["sourceId"],
                    )
                    batch.append((key, q))
            if batch:
                yield group, m, native, uid, digest(hashes), batch
    require(not selected, "unexpected awakening")


def run(source, out, workers, pilot):
    require(
        not out.is_relative_to(trial.ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, jobs in schedule(pilot):
        trial.previous.survey.druid.clone(source, out, native)
        verify_sources(source / native)
        original = verify_bundle(source / uid, uid)
        app = trial.previous.survey.seal(
            out,
            adapt(
                edition.adapt(
                    {n: (source / uid / n).read_bytes() for n in original}, kind
                )
            ),
        )
        require(app.name == new, "flight engine mismatch")
        pages = []
        for i in range(0, len(jobs), trial.STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + trial.STRIDE]]
            target = out / f"{new}-{i}.json"
            if not target.exists():
                data = trial.previous.survey.druid.jobs(app, qs, workers)
                trial.write(target, encode([digest(qs), digest(data), data]))
            a, b, rs = json.loads(target.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(rs) == len(qs),
                "changed reply",
            )
            pages.append([a, b])
            print(kind, m, i + len(qs), len(jobs), flush=True)
        heads.append([kind, m, native, uid, new, pages])
    trial.write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--pilot", action="store_true")
    a = parser.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot)
