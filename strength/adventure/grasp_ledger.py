"""Rebuild all requests and recover every completed and interrupted state."""

import json
from pathlib import Path

from . import grasp_care as care
from . import grasp_edition as direct
from . import grasp_escape as escape
from . import grasp_field as field
from . import grasp_reserve as ready
from . import grasp_side as sideprobe
from . import grasp_timing as timing
from . import grasp_trials as force
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

PHASES = {
    "force": force,
    "ready": ready,
    "field": field,
    "escape": escape,
    "care": care,
    "side": sideprobe,
}


def read(work, labels=PHASES):
    programs = {}
    heads = {}
    batches = {}
    for name in labels:
        phase = PHASES[name]
        folder = work / name
        spec, headers = json.loads((folder / "complete.json").read_bytes())
        require(
            spec
            == digest(phase.protocol())
            == digest(json.loads((folder / "plan.json").read_bytes())),
            "unregistered plan",
        )
        heads[name] = headers
        pool = []
        table = {}

        def key(entry, table=table, pool=pool):
            token = digest(entry)
            if token not in table:
                table[token] = len(pool)
                pool.append(entry)
            return table[token]

        positions = []
        for header in headers:
            uid, pins = header[-2:]
            programs[uid] = verify_bundle(folder / uid, uid)
            for i, pin in enumerate(pins):
                a, b, rows = json.loads((folder / f"{uid}-{60*i}.json").read_bytes())
                require([a, b] == pin and digest(rows) == b, "raw data drift")
                for row in rows:
                    if "first" in row:
                        positions.append([key(row["first"]), key(row["after"])])
                    else:
                        positions.append([key(row), None])
        batches[name] = (positions, pool)
    return {"heads": heads, "programs": programs}, batches


def unpack(index, batches, labels=PHASES):
    info = json.loads((force.previous.PUBLIC / "inputs.json").read_bytes())
    lookup = {(m, side): uid for m, side, _, uid, _ in info["runs"]["healed"][1]}
    parents = dict(lookup)
    preparation = {}
    programs = {**info["programs"], **index["programs"]}
    require(set(batches) == set(index["heads"]) == set(labels), "partial experiment")
    used = set()
    for name in labels:
        phase = PHASES[name]
        patch = {
            "force": direct,
            "ready": timing,
            "field": field,
            "escape": escape,
            "care": care,
            "side": sideprobe,
        }[name]
        positions, pool = batches[name]
        it = iter(positions)
        seen = set()
        for (m, side, uid, _, cases), hdr in zip(
            phase.schedule(), index["heads"][name], strict=True
        ):
            g, ref, src, engine, pins = hdr
            require(
                (
                    m,
                    side,
                    uid,
                    (preparation if name in ("care", "side") else parents)[m, side],
                )
                == (g, ref, lookup[m, side], src),
                "wrong parent",
            )
            files = programs[engine]
            original = programs[src]
            used.add(engine)
            if name == "field":
                preparation[m, side] = engine
            else:
                parents[m, side] = engine
            delta = set(patch.EDITS)
            if name == "force" and side:
                delta.add("storm.json")
            require(
                digest(files) == engine
                and set(files) == set(original) | set(patch.NEW)
                and {k for k in original if files[k] != original[k]} == delta
                and all(files[k] == sha((HERE / k).read_bytes()) for k in patch.NEW),
                "unregistered program edit",
            )
            for i, checks in zip(range(0, len(cases), 60), pins, strict=True):
                requests = []
                results = []
                for arm, role, seat, style, q in cases[i : i + 60]:
                    a, b = next(it)
                    for k in (a, b):
                        if k is not None:
                            require(
                                type(k) is int and 0 <= k < len(pool), "bad pool index"
                            )
                            seen.add(k)
                    item = (
                        pool[a] if b is None else {"first": pool[a], "after": pool[b]}
                    )
                    require(b is not None or name == "field", "lost an opening")
                    requests.append(q)
                    results.append(item)
                    seed = q["world"]["seed"]
                    yield m, (name, role, seat, style, seed), q, item
                require(
                    [digest(requests), digest(results)] == checks,
                    "different job or reply",
                )
        require(
            next(it, None) is None and seen == set(range(len(pool))),
            "unexpected receipt",
        )
    require(used == set(index["programs"]), "additional program")


def files(index, batches):
    out = {"inputs.json": encode(index)}
    for name, (positions, pool) in batches.items():
        out[name + ".json"] = encode(positions)
        out[name + ".jsonl"] = b"".join(encode(v) + b"\n" for v in pool)
    return out


def parse(path: Path):
    return json.loads((path / "inputs.json").read_bytes()), {
        name: (
            json.loads((path / (name + ".json")).read_bytes()),
            list(map(json.loads, (path / (name + ".jsonl")).read_bytes().splitlines())),
        )
        for name in PHASES
    }
