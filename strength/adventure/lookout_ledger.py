"""Round-trip the full paid state, retaining the exact parent and requests."""

import json
from dataclasses import dataclass

from . import lookout_bard as bard
from . import lookout_holdout as holdout
from . import lookout_pace as pace
from . import lookout_reach as reach
from . import lookout_trials as watch
from . import wing_ledger as old
from .field_profiles import require
from .live_pilot import sha
from .validation import digest, encode, verify_bundle


@dataclass(frozen=True)
class Continuation:
    cohort: str
    STRIDE = pace.STRIDE

    def schedule(self):
        return pace.plan(self.cohort)

    def protocol(self):
        return pace.contract(self.cohort)


PROGRAMS = {
    "watch": watch,
    "holdout": holdout,
    "reach": reach,
    "bard": bard,
    "scouts": Continuation("scouts"),
    "companions": Continuation("companions"),
}
SIZES = {
    "watch": 1148,
    "holdout": 256,
    "reach": 35,
    "bard": 564,
    "scouts": 968,
    "companions": 104,
}
PUBLIC = watch.PUBLIC


def collapse(study, r, put):
    if study in ("watch", "scouts", "reach", "holdout"):
        f = r["route"]
        parts = old.collapse("transfer", {**r, "route": None}, put)
        parts[1] = {k: put(v) for k, v in f.items()} if f else None
        return [parts, put(r["escape"]), put(r["care"])]
    t = r["source"]
    parts = old.collapse(
        "transfer", {"first": t["first"], "route": None, "visit": r["visit"]}, put
    )
    if t["probe"]:
        parts[1] = {k: put(v) for k, v in t["probe"].items()}
    return [parts, put(t["retreat"]), put(r["trip"])]


def restore(study, job, ids, get):
    role, arm, _, q = job
    (first, detail, nxt, visit), part, other = ids
    root = old.restore("transfer", (role, arm, q), (first, None, nxt, visit), get)
    f = {k: get(v) for k, v in detail.items()} if detail else None
    if study in ("watch", "scouts", "reach", "holdout"):
        return {**root, "route": f, "escape": get(part), "care": get(other)}
    return {
        "source": {
            "first": root["first"],
            "seed": root["seed"],
            "probe": f,
            "retreat": get(part),
        },
        "trip": get(other),
        "visit": root["visit"],
    }


def read(work, study):
    path = work / study
    app = PROGRAMS[study]
    info = json.loads((path / "complete.json").read_bytes())
    require(
        info[0] == digest(app.protocol())
        and (path / "plan.json").read_bytes() == encode(app.protocol()),
        "changed plan",
    )
    ids = []
    positions = {}
    pool = []
    programs = {}

    def put(value):
        token = digest(value)
        if token not in positions:
            positions[token] = len(pool)
            pool.append(value)
        return positions[token]

    for (*_, group), head in zip(app.schedule(), info[1], strict=True):
        program, stamps = head[-2:]
        programs[program] = verify_bundle(path / program, program)
        for start, stamp in zip(range(0, len(group), app.STRIDE), stamps, strict=True):
            tasks = group[start : start + app.STRIDE]
            a, b, rs = json.loads((path / f"{program}-{start}.json").read_bytes())
            require(
                [a, b] == stamp
                and digest([x[-1] for x in tasks]) == a
                and digest(rs) == b,
                "unbound results",
            )
            for job, r in zip(tasks, rs, strict=True):
                edges = collapse(study, r, put)
                require(restore(study, job, edges, pool.__getitem__) == r, "lost state")
                ids.append(edges)
    return {"info": info, "programs": programs, "unique": len(pool)}, ids, pool


def unpack(study, fields, edges, pool):
    app = PROGRAMS[study]
    spec, heads = fields["info"]
    require(
        spec == digest(app.protocol())
        and len(edges) == SIZES[study]
        and len(pool) == fields["unique"],
        "population mismatch",
    )
    if study in ("watch", "scouts", "reach", "holdout"):
        root = watch.PRIOR
        name = "passage"
        edition = reach if study in ("reach", "holdout") else watch.edition
    else:
        root = bard.wing_trials.PUBLIC
        name = "bard"
        edition = bard
    meta = json.loads((root / "summary.json").read_bytes())
    src = (root / (name + ".json")).read_bytes()
    require(meta["files"][name + ".json"] == sha(src), "changed ancestor")
    parent = json.loads(src)[0]["programs"]
    used = set()
    seen = set()

    def get(index):
        require(type(index) is int and 0 <= index < len(pool), "missing event")
        seen.add(index)
        return pool[index]

    it = iter(edges)
    added = edition.extras()
    for (m, uid, native, group), head in zip(app.schedule(), heads, strict=True):
        engine, stamps = head[-2:]
        old_files = parent[uid]
        new_files = fields["programs"][engine]
        used.add(engine)
        require(
            head[:-2] == [m, uid, native]
            and digest(old_files) == uid
            and digest(new_files) == engine
            and set(new_files) == set(old_files) | set(edition.NEW)
            and {k for k in old_files if old_files[k] != new_files[k]}
            == set(edition.EDITS)
            and all(new_files[k] == sha(added[k]) for k in edition.NEW),
            "unexpected implementation",
        )
        for start, stamp in zip(range(0, len(group), app.STRIDE), stamps, strict=True):
            tasks = group[start : start + app.STRIDE]
            replies = []
            for job in tasks:
                r = restore(study, job, next(it), get)
                replies.append(r)
                yield m, job, r
            require(
                stamp == [digest([x[-1] for x in tasks]), digest(replies)],
                "modified receipts",
            )
    require(
        next(it, None) is None
        and used == set(fields["programs"])
        and seen == set(range(len(pool))),
        "orphan records",
    )
