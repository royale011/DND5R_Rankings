"""Lossless receipt storage. Parent states must reconstruct the original bytes."""

import json

from . import wing_care as care
from . import wing_muster as roster
from . import wing_posts as posts
from . import wing_reserve as reserve
from . import wing_sensor as sensor
from . import wing_transfer as transfer
from . import wing_trials as bard
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

MODULES = {
    "bard": bard,
    "muster": roster,
    "transfer": transfer,
    "sensor": sensor,
    "reserve": reserve,
    "care": care,
    "posts": posts,
}
PART = 160


def collapse(n, r, put):
    if n == "care":
        return [*collapse("reserve", r, put), put(r["care"])]
    if n == "reserve":
        return [
            put(r["first"]),
            put(r["route"]) if r["route"] else None,
            collapse("sensor", r["retry"], put) if r["retry"] else None,
        ]
    if n == "sensor":
        return [put(r.get("first", r)), put(r["after"]) if "first" in r else None]
    if n == "muster":
        return [put(r["first"]), put(r["route"]) if r["route"] else None]
    visit = r["visit"]
    bits = None
    if visit:
        first = visit.get("first", visit)
        bits = [
            put(first["prior"]["last"]),
            put(first["after"]) if first["after"] else None,
            put(visit["after"]) if "first" in visit else None,
        ]
    if n in ("transfer", "posts"):
        return [
            put(r["first"]),
            put(r["route"]) if r["route"] else None,
            put(first["prior"]["next"]) if visit else None,
            bits,
        ]
    return [r["source"]["first"]["initial"]["prior"], put(r["trip"]), bits]


def restore(n, job, ids, get):
    _seat, _plan, q, *prior = job
    seed = q["world"]["seed"]
    if n == "care":
        return {**restore("reserve", job, ids[:3], get), "care": get(ids[3])}
    if n == "reserve":
        first, route, retry = ids
        return {
            "seed": seed,
            "first": get(first),
            "route": get(route) if route is not None else None,
            "retry": restore("sensor", job, retry, get) if retry else None,
        }
    if n == "sensor":
        a, b = ids
        return get(a) if b is None else {"first": get(a), "after": get(b)}
    if n == "muster":
        first, route = ids
        return {
            "seed": seed,
            "first": get(first),
            "route": None if route is None else get(route),
        }
    if n in ("transfer", "posts"):
        start, h, j, visit = ids
        first = get(start)
        source = {
            "seed": seed,
            "first": first,
            "route": get(h) if h is not None else None,
        }
        trip = get(j) if j is not None else None
    else:
        tag, j, visit = ids
        base = prior[0]
        first = base["first"]
        first = {**first, "initial": {**first["initial"], "prior": tag}}
        source = {**base, "first": first}
        trip = get(j)
    if visit:
        last, a, b = visit
        before = {
            "prior": {
                "seed": seed,
                "label": q["label"],
                **first,
                "next": trip,
                "last": get(last),
            },
            "after": get(a) if a is not None else None,
        }
        visit = before if b is None else {"first": before, "after": get(b)}
    if n in ("transfer", "posts"):
        return {**source, "visit": visit}
    return {"source": source, "trip": trip, "visit": visit}


def read(work, n):
    mod = MODULES[n]
    p = work / n
    info = json.loads((p / "complete.json").read_bytes())
    spec, heads = info
    require(
        spec == digest(mod.protocol())
        and encode(mod.protocol()) == (p / "plan.json").read_bytes(),
        "plan drift",
    )
    used = {}
    tables = []
    pool = []
    programs = {}

    def put(v):
        key = digest(v)
        if key not in used:
            used[key] = len(pool)
            pool.append(v)
        return used[key]

    for (m, uid, native, cases), header in zip(mod.schedule(), heads, strict=True):
        engine, pins = header[-2:]
        programs[engine] = verify_bundle(p / engine, engine)
        if n == "muster":
            programs[header[3]] = verify_bundle(p / header[3], header[3])
        for i, stamp in zip(range(0, len(cases), mod.STRIDE), pins, strict=True):
            a, b, rows = json.loads((p / f"{engine}-{i}.json").read_bytes())
            chunk = cases[i : i + mod.STRIDE]
            require(
                [a, b] == stamp
                and a == digest([x[2] for x in chunk])
                and b == digest(rows),
                "wrong request or response",
            )
            for job, r in zip(chunk, rows, strict=True):
                ids = collapse(n, r, put)
                require(restore(n, job, ids, pool.__getitem__) == r, "lost state")
                tables.append(ids)
    result = {"info": info, "programs": programs, "unique": len(pool)}
    if n in ("transfer", "sensor"):
        result["parents"] = {
            h[4]: verify_bundle(work / "muster" / h[4], h[4]) for h in heads
        }
    if n == "reserve":
        result["parents"] = {
            h[i]: verify_bundle(work / part / h[i], h[i])
            for h in heads
            for i, part in ((4, "sensor"), (5, "transfer"))
        }
    if n in ("care", "posts"):
        result["parents"] = {
            h[4]: verify_bundle(
                work / ("reserve" if n == "care" else "transfer") / h[4], h[4]
            )
            for h in heads
        }
    return result, tables, pool


def unpack(n, fields, table, pool):
    mod = MODULES[n]
    programs = fields["programs"]
    prev = json.loads((bard.PRIOR / "inputs.json").read_bytes())["programs"]
    used = set()
    seen = set()

    def get(i):
        require(type(i) is int and 0 <= i < len(pool), "missing occurrence")
        seen.add(i)
        return pool[i]

    records = iter(table)
    spec, heads = fields["info"]
    require(
        spec == digest(mod.protocol()) and fields["unique"] == len(pool),
        "unknown study",
    )
    for (m, uid, native, cases), header in zip(mod.schedule(), heads, strict=True):
        engine, pins = header[-2:]
        parent = prev[uid]
        if n == "muster":
            new = header[3]
            used.add(new)
            require(
                header[:-2] == [m, uid, native, new]
                and digest(programs[new]) == new
                and "packet.json" in programs[new],
                "unexpected party",
            )
            extra, patch = roster.team.NEW, roster.team.CHANGED
        elif n in ("care", "posts"):
            require(
                header[:3] == [m, uid, native] and len(header) == 7,
                "different treatment group",
            )
            parent = fields["parents"][header[4]]
            require(digest(parent) == header[4], "no authority")
            extra, patch = mod.NEW, mod.EDITS
        elif n == "reserve":
            sensor_id, physical = header[4:6]
            parent = fields["parents"][sensor_id]
            other = fields["parents"][physical]
            require(
                header[:3] == [m, uid, native]
                and len(header) == 8
                and digest(parent) == sensor_id
                and digest(other) == physical
                and all(
                    programs[engine][k] == other[k]
                    for k in reserve.FROM_SURVEY
                    if k not in reserve.EDITS
                ),
                "unrelated follow-up",
            )
            extra = tuple(k for k in reserve.FROM_SURVEY if k not in parent)
            patch = tuple(
                k for k in reserve.FROM_SURVEY if k in parent and parent[k] != other[k]
            ) + ("cove_west_run.mjs",)
        elif n in ("transfer", "sensor"):
            base = header[4]
            require(
                header[:3] == [m, uid, native]
                and len(header) == 7
                and digest(fields["parents"][base]) == base,
                "crew mismatch",
            )
            if n in ("transfer", "posts"):
                parent = fields["parents"][base]
                extra, patch = transfer.mark.NEW, transfer.mark.EDITS
            else:
                extra, patch = (), sensor.EDITS
        else:
            require(header[:-2] == [m, uid], "changed anchor")
            extra, patch = bard.edition.NEW, bard.edition.EDITS
        files = programs[engine]
        used.add(engine)
        require(
            digest(files) == engine
            and set(files) == set(parent) | set(extra)
            and {k for k in parent if files[k] != parent[k]} == set(patch)
            and (
                n == "reserve"
                or all(files[k] == sha((HERE / k).read_bytes()) for k in extra)
            ),
            "different application",
        )
        for i, stamp in zip(range(0, len(cases), mod.STRIDE), pins, strict=True):
            jobs = cases[i : i + mod.STRIDE]
            replies = []
            for job in jobs:
                seat, plan, q, *_ = job
                reply = restore(n, job, next(records), get)
                replies.append(reply)
                yield m, (n, seat, plan, q["world"]["seed"]), q, reply
            require(
                stamp == [digest([j[2] for j in jobs]), digest(replies)],
                "changed receipt",
            )
    require(
        next(records, None) is None
        and seen == set(range(len(pool)))
        and set(programs) == used,
        "unpaired evidence",
    )


def files(n, fields, table, pool):
    return {
        n + ".json": encode([fields, table]),
        **{
            f"{n}-{i//PART:02d}.jsonl": b"".join(
                encode(v) + b"\n" for v in pool[i : i + PART]
            )
            for i in range(0, len(pool), PART)
        },
    }


def parse(path, n):
    fields, table = json.loads((path / (n + ".json")).read_bytes())
    pool = []
    for i in range(0, fields["unique"], PART):
        pool.extend(
            map(
                json.loads,
                (path / f"{n}-{i//PART:02d}.jsonl").read_bytes().splitlines(),
            )
        )
    return fields, table, pool
