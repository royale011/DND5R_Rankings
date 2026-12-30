"""At the acid bank, compare an open dash with one last paid Hide, then leave either way."""

import json
from copy import deepcopy

from . import placement_cover
from . import placement_edition as edition
from . import placement_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest, encode, verify_bundle

STARTS = HERE / "placement_stops.json"


CONTACTS = HERE / "placement_contacts.json"


def select(root, phase="exit"):
    rows = []
    for tag in ("air", "moon"):
        for _, _, _, _, uid, jobs in trial.schedule(tag=tag):
            for i in range(0, len(jobs), trial.STRIDE):
                batch = jobs[i : i + trial.STRIDE]
                a, b, rs = json.loads((root / tag / f"{uid}-{i}.json").read_bytes())
                require(
                    a == digest([j[-1] for _, j in batch]) and b == digest(rs),
                    "stale starts",
                )
                for (k, _), r in zip(batch, rs, strict=True):
                    if (
                        bool(r["escape"])
                        if phase == "alarm"
                        else r["route"]["outcome"] == "outside-cover"
                    ):
                        rows.append(k)
    return encode(sorted(rows))


def adapt(files):
    # This pressure comparison requires an actual sighting of an openly
    # carried gem. Never grant the sentry the scout's route or a future spot.
    install(
        files,
        "lookout_watch.mjs",
        [
            (
                "      if (observer) {\n        if (!row.see) {",
                """      if(observer && w.dir===1 && w.dc===0 && h.held.get(traveler).includes('B13-gem')){
        assert.ok(inSight(fixed[EYES],last));
        row.action='warn';row.reason='open-cargo';
        row.observed={index:last,point:fixed[EYES].slice(),time:w.at};
      }else if (observer) {
        if (!row.see) {""",
            )
        ],
    )
    install(
        files,
        "bearing_alarm.mjs",
        [
            (
                "&& resolve().call.listeners.some(x=>x[3]||understands(x[0]))",
                "&& (resolve().reason==='open-cargo'||resolve().call.listeners.some(x=>x[3]||understands(x[0])))",
            ),
            (
                "v.post==='cave'&&!resolve().call.listeners.some",
                "v.post==='cave'&&resolve().reason!=='open-cargo'&&!resolve().call.listeners.some",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "  let direction = -1,",
                "  let dashInSight=false;\n  let direction = -1,",
            ),
            (
                "(!alert.active() && !dc && (i > 45",
                "(!alert.active() && !dc && !dashInSight && (i > 45",
            ),
            (
                """      for (let n = 0; n < 2 && !dc; n++) assert.ok(use(hide.id));
      if (!dc) return finish('outside-cover');""",
                """      const limit=h.situation.lastTry==='hide'?3:2;
      for(let n=0;n<limit&&!dc;n++){
        assert.ok(i===45&&!watch.visible(i)&&form.active()&&direction===1&&haul.started());
        assert.ok(use(hide.id));
        const rec=s.turns().at(-1);
        turns.push([rec.at,45,45,rec.moved,rec.movementBudget]);
        if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));
        watch.act(i,watch.log.at(-1).round+1);
        assert.ok(a.hp && !watch.visible(i) && !watch.poison());
      }
      assert.ok(hides.filter(x=>x.i===45).length===limit);
      if(!dc)dashInSight=true;""",
            ),
            (
                "check.seen(i,direction,incoming&&noticed.length?0:dc);",
                "check.seen(i,direction,dashInSight||incoming&&noticed.length?0:dc);",
            ),
            ("pause:stopAt,deep:", "rushed:dashInSight,pause:stopAt,deep:"),
        ],
    )
    from .placement_cover import apply

    return apply(files)


def window(files):
    # No need to guess what the next guard can see. The bird knows the
    # time of its appointment and the route it has just flown.
    install(
        adapt(files),
        "wing_flight.mjs",
        [
            ("let dashInSight=false;", "let dashInSight=false,clockPlan=null;"),
            (
                "const limit=h.situation.lastTry==='hide'?3:2;",
                """assert.equal(h.situation.lastTry,'window');
      const agreed=relief.mail().order;
      const before=legs.slice(0,legs.findIndex(x=>x[0]===45)+1);
      assert.ok(before.length===cove-45 && before.every((x,n)=>x[0]===cove-1-n));
      const path=before.reduce((n,x)=>n+x[3],0);
      const start=Math.max(clock(),s.session.nextOwnTurnAt(W));
      const reserve=6*Math.ceil(path/60);
      const limit=Math.floor((agreed.limit-start-reserve)/6);
      assert.ok(limit>=2 && agreed.party.includes(W));
      clockPlan={order:agreed.id,due:agreed.limit,path,start,reserve,limit};""",
            ),
            (
                "assert.ok(hides.filter(x=>x.i===45).length===limit);",
                "assert.ok(dc || hides.filter(x=>x.i===45).length===limit);",
            ),
            ("rushed:dashInSight,pause:", "clockPlan,rushed:dashInSight,pause:"),
        ],
    )
    return files


def edition_for(tag):
    return {"alarm": placement_cover.apply, "exit": adapt, "window": window}[tag]


def schedule(pilot=False, tag="exit"):
    source = CONTACTS if tag == "alarm" else STARTS
    apply = edition_for(tag)
    selected = set(map(tuple, json.loads(source.read_bytes())))
    for group in ("air", "moon"):
        for _, m, native, uid, _, jobs in trial.schedule(tag=group):
            (old,) = edition.store.values(edition.PARENT.read_bytes())
            manifest, body = old["air/" + m]
            require(uid == digest(manifest), "wrong flight")
            (post,) = edition.store.values((HERE / "placement_post.json").read_bytes())
            files = {k: v.encode() for k, v in {**body, **post}.items()}
            require(
                all(edition.sha(b) == manifest[n] for n, b in files.items()),
                "different observer",
            )
            hashes = {
                **manifest,
                **{
                    k: edition.sha(v)
                    for k, v in apply(edition.adapt(files, group)).items()
                },
            }
            batch = []
            for k, j in jobs:
                if k not in selected:
                    continue
                selected.remove(k)
                if pilot and len(batch) >= 2:
                    continue
                if tag == "alarm":
                    batch.append((k, j))
                    continue
                for attempt in ("window",) if tag == "window" else ("dash", "hide"):
                    q = deepcopy(j)
                    q[-1]["world"]["situation"]["lastTry"] = attempt
                    batch.append(((*k, attempt), q))
            if batch:
                yield group, m, native, uid, digest(hashes), batch
    require(not selected, "unknown turn")


def run(source, out, workers, pilot, tag="exit"):
    if tag in ("pace", "close"):
        from . import placement_pace

        plan = placement_pace.schedule

        def change(files, kind):
            return placement_pace.adapt(files, kind)
    elif tag == "witness":
        from . import placement_witness

        plan = placement_witness.schedule

        def change(files, kind):
            return placement_witness.adapt(files, kind)
    else:
        plan = schedule

        def change(files, kind):
            return edition_for(tag)(edition.adapt(files, kind))

    require(
        not out.is_relative_to(trial.ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, jobs in plan(pilot, tag):
        trial.previous.survey.druid.clone(source, out, native)
        original = verify_bundle(source / uid, uid)
        app = trial.previous.survey.seal(
            out,
            change({n: (source / uid / n).read_bytes() for n in original}, kind),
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
    parser.add_argument("--tag", choices=("alarm", "exit", "window"), default="exit")
    a = parser.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot, a.tag)
