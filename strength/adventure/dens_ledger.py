"""No synthetic restarts. Recover the native streams by replaying their public prefixes."""

import json

from . import dens_entry as entryrun
from . import dens_mirror as mirror
from . import dens_news as news
from . import dens_repair as repair
from . import dens_return as home
from . import dens_split as split
from . import dens_trials as lanes
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

PHASES = {
    "trail": lanes,
    "repair": repair,
    "news": news,
    "mirror": mirror,
    "entry": entryrun,
    "return": home,
    "split": split,
}
STRIDE = {
    "trail": 30,
    "repair": 60,
    "news": 48,
    "mirror": 40,
    "entry": 32,
    "return": 32,
    "split": 48,
}
PUBLIC = lanes.PUBLIC


def groups(name):
    if name == "trail":
        for m, side, uid, _, rows in lanes.seeds():
            yield m, side, uid, [
                (
                    seat,
                    role,
                    direction,
                    arm,
                    dict(
                        q,
                        world=dict(
                            q["world"],
                            situation={
                                **q["world"]["situation"],
                                "dens": {**lanes.DEFAULT, **cfg},
                            },
                        ),
                    ),
                    (first, previous),
                )
                for seat, role, direction, q, first, previous in rows
                for arm, cfg in lanes.ARMS.items()
            ]
    elif name in ("entry", "return"):
        path = entryrun.ORIGIN
        table = iter(json.loads((path / "field.json").read_bytes()))
        old = [json.loads(v) for v in (path / "field.jsonl").read_bytes().splitlines()]
        for (m, uid, _, jobs), (mode, _, _, _, cases) in zip(
            PHASES[name].schedule(), entryrun.starts.schedule(), strict=True
        ):
            src = {}
            for _, role, _, arm, q in cases:
                i, _ = next(table)
                if arm == "step" and role in ("Ref", "Wizard"):
                    first = old[i]["prior"]
                    require(
                        m == mode and first["seed"] == q["world"]["seed"],
                        "reordered opening",
                    )
                    src[role, first["seed"]] = {
                        k: v
                        for k, v in first.items()
                        if k not in ("label", "last", "next", "seed")
                    }
            yield m, None, uid, [
                (seat, "Bard", "inbound", arm, q, src[seat, q["world"]["seed"]])
                for seat, arm, q in jobs
            ]
        require(next(table, None) is None, "extra field row")
    elif name == "split":
        for m, uid, _, jobs in split.schedule():
            yield m, True, uid, [
                (
                    seat,
                    "guest" if seat == "Barbarian" else "guard",
                    "east",
                    arm,
                    q,
                    None,
                )
                for seat, arm, q in jobs
            ]
    elif name == "repair":
        for m, uid, _, jobs in repair.schedule():
            yield m, None, uid, [
                ("Wizard", "guide", "corrected", arm, q, (original, last))
                for arm, q, original, last in jobs
            ]
    else:
        for m, uid, _, jobs in PHASES[name].schedule():
            yield m, False, uid, [
                ("Wizard", companion, "informed", arm, q, None)
                for companion, arm, q in jobs
            ]


def original(entry, token):
    return {
        **entry,
        "prior": lanes.old.ready.ordinary.shared.main.parent.reproduce(
            entry["prior"], token
        ),
    }


def restore(name, job, entry, load):
    _seat, _role, _direction, _arm, q, previous = job
    if name == "trail":
        tag, snapshot, result = entry
        first = original(previous[0], tag)
        prior = {"first": first, "after": load(snapshot)}
        return prior if result is None else {"previous": prior, "route": load(result)}
    if name == "split":
        i, j, z = entry
        old = load(i) if j is None else {"first": load(i), "after": load(j)}
        return old if z is None else {"previous": old, "route": load(z)}
    if name == "return":
        return {**restore("entry", job, entry[:2], load), "retreat": load(entry[2])}
    if name == "entry":
        tag, probe = entry
        first = {**previous, "initial": {**previous["initial"], "prior": tag}}
        seed = q["world"]["seed"]
        if probe is None:
            return {"prior": dict(first, seed=seed, label=q["label"]), "after": None}
        return {"seed": seed, "first": first, "probe": load(probe)}
    if name == "repair":
        tag, sample = entry
        before, last = previous
        r = repair.edge.study.check.prefix(before, q, tag, last)
        return {
            **r,
            "next": {**r["next"], "eye": {**r["next"]["eye"], "log": load(sample)}},
        }
    i, j = entry
    return load(i) if j is None else {"first": load(i), "after": load(j)}


def read(work, phases=PHASES):
    manifest = {}
    tables = {}
    programs = {}
    for name in phases:
        folder = work / name
        spec, heads = json.loads((folder / "complete.json").read_bytes())
        require(
            spec == digest(PHASES[name].protocol())
            and encode(PHASES[name].protocol()) == (folder / "plan.json").read_bytes(),
            "wrong plan",
        )
        manifest[name] = [spec, heads]
        values = []
        pool = []
        seen = {}

        def put(v, seen=seen, pool=pool):
            h = digest(v)
            if h not in seen:
                seen[h] = len(pool)
                pool.append(v)
            return seen[h]

        for (m, side, uid, cases), header in zip(groups(name), heads, strict=True):
            engine, pins = header[-2:]
            programs[engine] = verify_bundle(folder / engine, engine)
            step = STRIDE[name]
            for start, stamp in zip(range(0, len(cases), step), pins, strict=True):
                a, b, rows = json.loads(
                    (folder / f"{engine}-{start}.json").read_bytes()
                )
                jobs = cases[start : start + step]
                require(
                    [a, b] == stamp
                    and digest(rows) == b
                    and a == digest([j[4] for j in jobs]),
                    "different inputs",
                )
                for job, r in zip(jobs, rows, strict=True):
                    if name == "trail":
                        z = r.get("previous", r)
                        values.append(
                            [
                                z["first"]["prior"]["initial"]["prior"],
                                put(z["after"]),
                                put(r["route"]) if "route" in r else None,
                            ]
                        )
                    elif name == "split":
                        before = r.get("previous", r)
                        values.append(
                            [
                                put(before.get("first", before)),
                                put(before["after"]) if "first" in before else None,
                                put(r["route"]) if "route" in r else None,
                            ]
                        )
                    elif name in ("entry", "return"):
                        source = r.get("first", r.get("prior"))
                        values.append(
                            [
                                source["initial"]["prior"],
                                put(r["probe"]) if "probe" in r else None,
                            ]
                        )
                        if name == "return":
                            values[-1].append(put(r["retreat"]))
                    elif name == "repair":
                        values.append(
                            [r["initial"]["prior"], put(r["next"]["eye"]["log"])]
                        )
                    else:
                        values.append(
                            [put(r["first"]), put(r["after"])]
                            if "first" in r
                            else [put(r), None]
                        )
                    require(
                        restore(name, job, values[-1], pool.__getitem__) == r,
                        "changed earlier state",
                    )
        tables[name] = (values, pool)
    return {"studies": manifest, "programs": programs}, tables


def unpack(meta, tables, phases=PHASES):
    old = json.loads((PUBLIC.with_name("grasp-20261216") / "inputs.json").read_bytes())[
        "programs"
    ]
    old.update(
        json.loads((repair.edge.study.PUBLIC / "inputs.json").read_bytes())["codes"]
    )
    used = set()
    require(set(meta["studies"]) == set(tables) == set(phases), "partial experiment")
    for name in phases:
        module = PHASES[name]
        spec, heads = meta["studies"][name]
        require(digest(module.protocol()) == spec, "changed plan")
        values, pool = tables[name]
        it = iter(values)
        control = set()

        def get(i, control=control, pool=pool):
            require(type(i) is int and 0 <= i < len(pool), "invalid snapshot")
            control.add(i)
            return pool[i]

        for (m, side, uid, cases), header in zip(groups(name), heads, strict=True):
            engine, pins = header[-2:]
            if name == "split":
                prev = next(
                    t for t in meta["studies"]["trail"][1] if t[:3] == [m, True, uid]
                )
                uid = prev[3]
                base = meta["programs"][uid]
            elif name == "mirror":
                prev = next(t for t in meta["studies"]["news"][1] if t[0] == m)
                require(prev[1] == uid, "unexpected mirrored casting program")
                uid = prev[2]
                base = meta["programs"][uid]
            else:
                base = old[uid]
            files = meta["programs"][engine]
            hdr = [m, side, uid] if name == "trail" else [m, uid]
            added, edits = {
                "trail": (lanes.edition.NEW, lanes.edition.EDITS),
                "split": (split.NEW, split.EDITS),
                "news": (news.NEW, news.EDITS),
                "entry": (entryrun.NEW, entryrun.EDITS),
                "return": (home.NEW, home.EDITS),
                "mirror": (mirror.NEW, mirror.EDITS),
                "repair": (repair.NEW, (repair.PATCH,)),
            }[name]
            originals = {k: (HERE / k).read_bytes() for k in added}
            if name == "return":
                home.watch(originals)
            require(
                header[:-2] == hdr
                and digest(files) == engine
                and set(files) == set(base) | set(added)
                and {k for k in base if base[k] != files[k]} == set(edits)
                and all(files[k] == sha(originals[k]) for k in added),
                "changed bundle " + name,
            )
            used.add(engine)
            step = STRIDE[name]
            for start, stamp in zip(range(0, len(cases), step), pins, strict=True):
                jobs = []
                rows = []
                for task in cases[start : start + step]:
                    seat, role, direction, arm, q, prev = task
                    r = restore(name, task, next(it), get)
                    jobs.append(q)
                    rows.append(r)
                    yield m, (
                        name,
                        seat,
                        role,
                        direction,
                        arm,
                        q["world"]["seed"],
                    ), q, r, prev
                require(
                    [digest(jobs), digest(rows)] == stamp,
                    "input or reply hash mismatch",
                )
        require(
            next(it, None) is None and control == set(range(len(pool))),
            "unmatched receipt",
        )
    require(used == set(meta["programs"]), "untracked engine")


def files(meta, tables):
    out = {"inputs.json": encode(meta)}
    for name, (rows, pool) in tables.items():
        out[name + ".json"] = encode(rows)
        out[name + ".jsonl"] = b"".join(encode(v) + b"\n" for v in pool)
    return out


def parse(src, phases=PHASES):
    return json.loads((src / "inputs.json").read_bytes()), {
        n: (
            json.loads((src / (n + ".json")).read_bytes()),
            list(map(json.loads, (src / (n + ".jsonl")).read_bytes().splitlines())),
        )
        for n in phases
    }
