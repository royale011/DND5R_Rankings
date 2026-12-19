"""Join new observations to the exact parent receipts without shipping another copy."""

import json
from functools import lru_cache

from . import bearing_follow as follow
from . import bearing_height as height
from . import bearing_losses as losses
from . import bearing_passage as passage
from . import bearing_posts as posts
from . import bearing_trials as trials
from . import wing_ledger as old
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

MODULES = {
    "track": trials,
    "loss": losses,
    "posts": posts,
    "upper": height,
    "follow": follow,
    "passage": passage,
}
COUNTS = {
    "track": 1390,
    "loss": 150,
    "posts": 96,
    "upper": 646,
    "follow": 132,
    "passage": 82,
}


def batches(study):
    for block in MODULES[study].schedule():
        yield ("transfer", *block) if study == "track" else block


def key(m, job):
    return m, job[0], job[1], job[-1]["world"]["seed"]


@lru_cache(maxsize=4)
def parents(n):
    fields, table, pool = old.parse(trials.PRIOR, n)
    if n == "care":
        _, ref = parents("transfer")
        return fields["programs"], ref
    ids = iter(table)
    ref = {}
    for m, _, _, group in old.MODULES[n].schedule():
        for job in group:
            k = key(m, job)
            require(k not in ref, "ambiguous opening")
            ref[k] = old.restore(n, job, next(ids), pool.__getitem__)
    require(next(ids, None) is None, "unclaimed origin")
    return fields["programs"], ref


def combine(base, change, get):
    return {**base, **{k: get(v) for k, v in change.items()}}


def collapse(n, r, base, put):
    route = r["route"]
    changes = {}
    if route:
        for k, v in route.items():
            if k not in base["route"] or base["route"][k] != v:
                changes[k] = put(v)
    visit = r.get("visit")
    grant = None
    if visit:
        v = visit.get("first", visit)
        grant = [put(v["prior"][name]) for name in ("next", "last")] + [
            put(v["after"]),
            put(visit["after"]) if "first" in visit else None,
        ]
    return [
        put(r["first"]["initial"]["prior"]),
        changes,
        grant,
        put({k: r[k] for k in ("loss", "escape", "care") if k in r})
        if "loss" in r or "escape" in r or "care" in r
        else None,
    ]


def restore(n, job, ids, base, get):
    tag, changes, grant, loss = ids
    first = base["first"]
    first = {**first, "initial": {**first["initial"], "prior": get(tag)}}
    route = base["route"]
    result = {
        "seed": base["seed"],
        "first": first,
        "route": combine(route, changes, get) if route else None,
    }
    require(route or not changes, "orphan change")
    if n != "muster":
        visit = None
        if grant:
            advance, last, a, b = grant
            prior = {
                "seed": base["seed"],
                "label": job[-1]["label"],
                **first,
                "next": get(advance),
                "last": get(last),
            }
            visit = {"prior": prior, "after": get(a)}
            if b is not None:
                visit = {"first": visit, "after": get(b)}
        result["visit"] = visit
    else:
        require(not grant, "view-only relay")
    if loss is not None:
        result.update(get(loss))
    return result


def read(work, study):
    p = work / study
    mod = MODULES[study]
    info = json.loads((p / "complete.json").read_bytes())
    spec, heads = info
    require(
        encode(mod.protocol()) == (p / "plan.json").read_bytes()
        and spec == digest(mod.protocol()),
        "changed plan",
    )
    pool = []
    unique = {}
    table = []
    programs = {}

    def put(value):
        tag = digest(value)
        if tag not in unique:
            unique[tag] = len(pool)
            pool.append(value)
        return unique[tag]

    prior = None
    for (n, m, uid, native, group), head in zip(batches(study), heads, strict=True):
        if prior != n:
            _, base = parents(n)
            prior = n
        engine, stamps = head[-2:]
        programs[engine] = verify_bundle(p / engine, engine)
        for i, stamp in zip(range(0, len(group), mod.STRIDE), stamps, strict=True):
            jobs = group[i : i + mod.STRIDE]
            a, b, replies = json.loads((p / f"{engine}-{i}.json").read_bytes())
            require(
                [a, b] == stamp
                and a == digest([x[-1] for x in jobs])
                and b == digest(replies),
                "bad chunk",
            )
            for job, r in zip(jobs, replies, strict=True):
                parent = base[key(m, job)]
                ids = collapse(n, r, parent, put)
                require(
                    restore(n, job, ids, parent, pool.__getitem__) == r, "lost state"
                )
                table.append(ids)
    return {"info": info, "programs": programs, "unique": len(pool)}, table, pool


def unpack(study, fields, table, pool):
    mod = MODULES[study]
    programs = fields["programs"]
    spec, heads = fields["info"]
    require(
        spec == digest(mod.protocol())
        and fields["unique"] == len(pool)
        and len(table) == COUNTS[study],
        "wrong population",
    )
    seen = set()
    used = set()
    records = iter(table)

    def get(i):
        require(type(i) is int and 0 <= i < len(pool), "unknown occurrence")
        seen.add(i)
        return pool[i]

    prior = None
    for (n, m, uid, native, group), head in zip(batches(study), heads, strict=True):
        if prior != n:
            source, base = parents(n)
            prior = n
        engine, stamps = head[-2:]
        app = programs[engine]
        parent = source[uid]
        used.add(engine)
        include = n != "muster"
        extra = set(trials.edition.NEW if include else ())
        changes = set(trials.edition.EDITS if include else ())
        if study in ("loss", "follow"):
            extra.update(losses.NEW)
            changes.update(losses.EDITS)
        if study == "posts":
            extra.update(posts.NEW)
            changes.update(posts.EDITS)
        if study == "upper":
            changes.update(height.EDITS)
        verify = posts.added(n) if study == "posts" else {}
        check = ([n] if study != "track" else []) + [m, uid, native]
        if study == "follow":
            check += head[4:6]
            extra.update(posts.NEW)
            changes.add("contest_day.mjs")
            verify = follow.extras()
            verify["bearing_fall.mjs"] = follow.falls()
        if study == "passage":
            check += head[4:6]
            extra.update(passage.NEW)
            changes.update(height.EDITS)
            changes.update(passage.EDITS)
            ancestor = json.loads((trials.PRIOR / "care.json").read_bytes())[0][
                "programs"
            ][head[5]]
            require(
                digest(ancestor) == head[5]
                and app["bearing_eye.mjs"] == ancestor["treasury_finish.mjs"]
                and all(app[key] == ancestor[key] for key in passage.FEED),
                "borrowed eye",
            )
        require(
            head[:-2] == check
            and digest(parent) == uid
            and digest(app) == engine
            and set(app) == set(parent) | extra
            and {k for k in parent if app[k] != parent[k]} == changes
            and all(
                app[k] == sha(verify[k] if k in verify else (HERE / k).read_bytes())
                for k in extra
                if k != "bearing_eye.mjs"
            ),
            "foreign program",
        )
        for i, stamp in zip(range(0, len(group), mod.STRIDE), stamps, strict=True):
            jobs = group[i : i + mod.STRIDE]
            replies = []
            for job in jobs:
                parent = base[key(m, job)]
                r = restore(n, job, next(records), parent, get)
                replies.append(r)
                yield n, m, job, parent, r
            require(
                stamp == [digest([x[-1] for x in jobs]), digest(replies)],
                "receipt changed",
            )
    require(
        next(records, None) is None
        and seen == set(range(len(pool)))
        and used == set(programs),
        "orphan records",
    )
