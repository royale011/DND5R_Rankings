"""Content-address identical event lists. Keep raw bytes independently reconstructible."""

import base64
import json
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from . import signal_crew as crew
from . import signal_gate as gate
from . import signal_limit as limit
from . import signal_pressure as pressure
from . import signal_restore as renew
from . import signal_roster as roster
from . import signal_sight as sight
from . import signal_trials as trials
from .field_profiles import require
from .live_pilot import HERE, sha, write
from .validation import digest, encode, verify_bundle

MODULES = {
    "crew": crew,
    "pressure": pressure,
    "rescue": trials,
    "roster": roster,
    "sight": sight,
    "gate": gate,
    "limit": limit,
    "restore": renew,
}
SIZES = {
    "crew": 1536,
    "pressure": 768,
    "rescue": 1643,
    "roster": 1024,
    "sight": 512,
    "gate": 584,
    "limit": 381,
    "restore": 25,
}
PUBLIC = crew.PUBLIC
LIMIT = 4 * 1024**2


def split(r, put):
    # Movement and perception records repeat across teams much more
    # often than the full session does. Keep each ID and action time.
    def parts(v, unfold=()):
        if v is None:
            return None
        return {
            k: (parts(w) if k in unfold and isinstance(w, dict) else put(w))
            for k, w in v.items()
        }

    first = parts(r["first"], ("log",))
    slots = [
        first,
        parts(r["route"]),
        parts(r["escape"]),
        put(r["released"]),
        put(r["final"]),
    ]
    if "rescue" in r:
        slots.extend([parts(r["rescue"], ("mail", "aid")), parts(r["later"])])
        v = r["visit"]
        visit = None
        if v:
            a = v.get("first", v)
            p = a["prior"]
            require(all(r["first"][k] == p[k] for k in r["first"]), "different opening")
            rest = {k: w for k, w in p.items() if k not in r["first"]}
            visit = [
                parts(rest),
                put(a["after"]),
                put(v["after"]) if "first" in v else None,
            ]
        slots.append(visit)
    return slots


def restore(job, slots, get):
    def expand(q):
        if q is None:
            return None
        return {k: expand(v) if type(v) is dict else get(v) for k, v in q.items()}

    a, b, c, d, e, *tail = slots
    first = expand(a)
    row = {
        "seed": job[-1]["world"]["seed"],
        "first": first,
        "route": expand(b),
        "escape": expand(c),
        "released": get(d),
        "final": get(e),
    }
    if tail:
        rescue, later, ids = tail
        visit = None
        if ids:
            left, after, extra = ids
            before = {"prior": {**first, **expand(left)}, "after": get(after)}
            visit = (
                {"first": before, "after": get(extra)} if extra is not None else before
            )
        row.update(rescue=expand(rescue), later=expand(later), visit=visit)
    return row


def compact(pool):
    page = []
    size = 2
    for blob in pool:
        require(len(blob) + 2 < LIMIT, "oversized record")
        if size + len(blob) + 1 > LIMIT:
            yield block(page)
            page = []
            size = 2
        page.append(blob)
        size += len(blob) + 1
    if page:
        yield block(page)


def block(blobs):
    raw = b"[" + b",".join(blobs) + b"]"
    compressed = zlib.compress(raw, 6)
    return encode(
        {
            "values": len(blobs),
            "bytes": len(raw),
            "sha256": sha(raw),
            "zlib": base64.b64encode(compressed).decode("ascii"),
        }
    )


def values(blob):
    v = json.loads(blob)
    require(
        0 < v["bytes"] <= LIMIT and len(v["zlib"]) < 2 * LIMIT, "invalid frame size"
    )
    data = base64.b64decode(v["zlib"], validate=True)
    stream = zlib.decompressobj()
    raw = stream.decompress(data, LIMIT + 1)
    require(
        stream.eof
        and not stream.unused_data
        and not stream.unconsumed_tail
        and v["bytes"] == len(raw)
        and v["sha256"] == sha(raw),
        "incomplete frame",
    )
    rows = json.loads(raw)
    require(isinstance(rows, list) and len(rows) == v["values"], "unmatched events")
    return rows


def build(root, n):
    folder = root / n
    mod = MODULES[n]
    spec = mod.protocol()
    info = json.loads((folder / "complete.json").read_bytes())
    require(
        info[0] == digest(spec) and (folder / "plan.json").read_bytes() == encode(spec),
        "unbound program",
    )
    programs = {}
    table = []
    positions = {}
    pool = []

    def put(v):
        data = encode(v)
        token = sha(data)
        if token not in positions:
            positions[token] = len(pool)
            pool.append(data)
        return positions[token]

    scenarios = (
        mod.schedule()
        if n in ("crew", "pressure", "sight")
        else mod.schedule(root / "crew")
    )
    for (m, uid, native, group), h in zip(scenarios, info[1], strict=True):
        require(h[:3] == [m, uid, native], "wrong input")
        engine, stamps = h[-2:]
        programs[engine] = verify_bundle(folder / engine, engine)
        for j, stamp in zip(
            range(0, len(group), getattr(mod, "STRIDE", trials.STRIDE)),
            stamps,
            strict=True,
        ):
            tasks = group[j : j + getattr(mod, "STRIDE", trials.STRIDE)]
            a, b, rows = json.loads((folder / f"{engine}-{j}.json").read_bytes())
            require(
                [a, b] == stamp
                and a == digest([q[-1] for q in tasks])
                and b == digest(rows),
                "wrong responses",
            )
            for job, r in zip(tasks, rows, strict=True):
                require(r["seed"] == job[-1]["world"]["seed"], "unmatched seed")
                table.append(split(r, put))
    frames = list(compact(pool))
    index = {
        "plan": info,
        "programs": programs,
        "count": len(pool),
        "frames": [sha(v) for v in frames],
        "episodes": table,
    }
    return {
        n + ".json": encode(index),
        **{f"{n}-{i:03}.json": value for i, value in enumerate(frames)},
    }


def read(path, n):
    index = (path / (n + ".json")).read_bytes()
    return {
        n + ".json": index,
        **{
            f"{n}-{i:03}.json": (path / f"{n}-{i:03}.json").read_bytes()
            for i in range(len(json.loads(index)["frames"]))
        },
    }


def unpack(n, files, fore):
    meta = json.loads(files[n + ".json"])
    mod = MODULES[n]
    pool = []
    for j, expected in enumerate(meta["frames"]):
        block = files[f"{n}-{j:03}.json"]
        require(sha(block) == expected, "changed frame")
        pool.extend(values(block))
    seen = set()

    def get(i):
        require(type(i) is int and 0 <= i < len(pool), "unrecorded event")
        seen.add(i)
        return pool[i]

    require(
        meta["plan"][0] == digest(mod.protocol())
        and len(pool) == meta["count"]
        and len(meta["episodes"]) == SIZES[n],
        "mismatched population",
    )
    primary = n in ("crew", "pressure", "sight")
    if primary:
        ref = (crew.prior.PUBLIC / "reach.json").read_bytes()
        require(
            sha(ref)
            == json.loads((crew.prior.PUBLIC / "summary.json").read_bytes())["files"][
                "reach.json"
            ],
            "changed parent",
        )
        source = json.loads(ref)[0]["programs"]
    else:
        source = fore["programs"]
    todo = iter(meta["episodes"])
    used = set()
    with TemporaryDirectory(prefix="signal-read-") as tmp:
        if not primary:
            write(Path(tmp) / "complete.json", encode(fore["plan"]))
        scenarios = mod.schedule() if primary else mod.schedule(Path(tmp))
        for (m, uid, native, group), h in zip(scenarios, meta["plan"][1], strict=True):
            app, pins = h[-2:]
            used.add(app)
            implementation = meta["programs"][app]
            parent = source[uid]
            extra, edits = (
                (mod.NEW, mod.EDITS)
                if primary or n in ("restore", "gate", "limit")
                else (trials.edition.NEW, trials.edition.EDITS)
            )
            require(
                h[:3] == [m, uid, native]
                and digest(parent) == uid
                and digest(implementation) == app
                and set(implementation) == set(parent) | set(extra)
                and {k for k in parent if parent[k] != implementation[k]} == set(edits)
                and all(
                    implementation[k]
                    == sha(
                        limit.party_bytes()
                        if n == "limit" and k == "signal_party.mjs"
                        else (HERE / k).read_bytes()
                    )
                    for k in extra
                ),
                "unverified implementation",
            )
            for j, stamp in zip(
                range(0, len(group), getattr(mod, "STRIDE", trials.STRIDE)),
                pins,
                strict=True,
            ):
                jobs = group[j : j + getattr(mod, "STRIDE", trials.STRIDE)]
                replies = []
                for job in jobs:
                    r = restore(job, next(todo), get)
                    replies.append(r)
                    yield m, job, r
                require(
                    stamp == [digest([q[-1] for q in jobs]), digest(replies)],
                    "mismatch after recovery",
                )
    require(
        used == set(meta["programs"])
        and next(todo, None) is None
        and len(seen) == len(pool),
        "orphan evidence",
    )
