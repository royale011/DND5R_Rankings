"""Reconstruct the held-out trials. Store repeated event payloads once within each day."""

import json
from collections import Counter

from . import aftermath_audit as audit
from . import aftermath_follow as continued
from . import aftermath_trials as trials
from . import grid_policy
from .aftermath_edition import BASES
from .aftermath_scores import key
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .stone_days import lines
from .survival_score import CARDS
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/aftermath-20261214"
FIELDS = (
    "begin",
    "end",
    "loc",
    "events",
    "views",
    "paid",
    "orders",
    "frames",
    "reactions",
    "withdrawal",
    "checks",
    "objective",
    "custody",
    "freedom",
)
STREAMS = {
    "events",
    "views",
    "paid",
    "orders",
    "frames",
    "reactions",
    "checks",
    "custody",
}
DAYS = tuple(t for t in CARDS if t in BASES)


def load_day(work, day):
    source = work / day
    label = json.loads((source / "plan.json").read_bytes())
    seals = json.loads((source / "results.json").read_bytes())
    require(seals["manifest"] == digest(label), "corrupt manifest")
    base = work / "bases" / BASES[day][0]
    for _, name in label["programs"]:
        verify_bundle(base / name, name)
    rows = []
    for q, pin in zip(trials.plans(day, False), seals["records"], strict=True):
        row = trials.load(source / (digest(q) + ".json.gz"))
        require(pin == digest(row), "changed raw observation")
        rows.append(row)
    if day == "2A":
        proofs = json.loads((work / "follow" / "checks.json").read_bytes())
        require(proofs["observer"] == sha(continued.extend()), "outdated continuation")
        selected = {key(r["input"]) for r in rows if continued.active(r["observation"])}
        wanted = {digest(r["input"]) for r in rows if key(r["input"]) in selected}
        require(wanted == set(proofs["cases"]), "one-sided extension")
        for n, r in enumerate(rows):
            token = digest(r["input"])
            if token not in wanted:
                continue
            amended = trials.load(work / "follow" / (token + ".json.gz"))
            require(
                proofs["cases"][token] == digest(amended)
                and amended["input"] == r["input"]
                and r["edition"] == amended["edition"],
                "different continuation",
            )
            continued.check(r["observation"], amended["observation"])
            rows[n] = amended
        label["continued"] = proofs
    return label, rows


def condense(day, rows):
    # Audit individual legs first. Multiplicities are for audit coverage
    # only; a long route does not get a larger statistical weight.
    audit_rows = {}
    for rule in grid_policy.MODES:
        audit_rows[rule] = {"ranges": Counter(), "steps": Counter()}
    for item in rows:
        r = item["observation"]
        if day == "4D":
            continue
        mode = item["input"]["mode"]
        g = r.pop("geo")
        try:
            measurements, steps = audit.geometry(day, mode, g)
        except grid_policy.RangeConflict as error:
            r["geometry"] = {"rejected": str(error), "proof": digest(g)}
            continue
        shared = audit_rows[mode]
        for x, y, z, c, n in g["ranges"]:
            shared["ranges"][x, y, z, c] += n
        for m in g["moves"]:
            if day == "2A":
                _, _, _, at, _, carry, _, _, _, path, costs, slows, _ = m
                for point, cost, slow in zip(path, costs, slows, strict=True):
                    vec = tuple(abs(x - y) for x, y in zip(at, point, strict=True))
                    shared["steps"][*vec, carry, slow, cost] += 1
                    carry ^= int(vec[0] == vec[1] and mode == "alternating")
                    at = point
            else:
                _, _, a, b, carry, _, cost, _ = m
                shared["steps"][abs(a[0] - b[0]), abs(a[1] - b[1]), carry, 0, cost] += 1
        r["geometry"] = {
            "proof": digest(g),
            "steps": steps,
            "measurements": measurements,
        }
    return (
        {
            rule: {
                part: [[*k, n] for k, n in sorted(hist.items())]
                for part, hist in h.items()
            }
            for rule, h in audit_rows.items()
        }
        if day != "4D"
        else {}
    )


def encode_rows(rows):
    fields = {}

    def ident(value):
        return fields.setdefault(encode(value), len(fields))

    paths = []
    for item in rows:
        movie = item["observation"]
        head = {k: v for k, v in movie.items() if k not in FIELDS}
        groups = {
            field: (
                list(map(ident, movie[field]))
                if field in STREAMS
                else ident(movie[field])
            )
            for field in FIELDS
            if field in movie
        }
        paths.append(
            [{k: v for k, v in item.items() if k != "observation"}, head, groups]
        )
    return lines(paths), b"".join(k + b"\n" for k in fields)


def decode_rows(root, day):
    # Independent JSON objects even when two otherwise unrelated records
    # contain byte-identical events.
    data = (root / (day + "-events.jsonl")).read_bytes().splitlines()

    def lookup(k):
        require(type(k) is int and 0 <= k < len(data), "unbound event")
        return json.loads(data[k])

    rows = []
    for line in (root / (day + "-trials.jsonl")).read_bytes().splitlines():
        item, r, group = json.loads(line)
        require(
            not set(group) & set(r) and set(group) <= set(FIELDS),
            "duplicate observation",
        )
        for k, v in group.items():
            r[k] = list(map(lookup, v)) if k in STREAMS else lookup(v)
        rows.append({**item, "observation": r})
    return rows


def check_geometry(mode, hist, entries):
    # Reprice the distinct measurements again in the public archive.
    count = Counter()
    for r in entries.values():
        if "rejected" in r["geometry"]:
            continue
        count.update({p: r["geometry"][p] for p in ("measurements", "steps")})
        require(len(r["geometry"]["proof"]) == 64, "missing movement receipt")
    ranges = steps = 0
    for x, y, z, price, hits in hist["ranges"]:
        require(hits > 0, "missing range tally")
        grid_policy.consistent(
            audit.span(mode, (x, y, z)) == price, "unverifiable range"
        )
        ranges += hits
    for x, y, carry, slow, cost, hits in hist["steps"]:
        require(hits > 0 and carry in (0, 1) and slow in (0, 1), "bad edge")
        grid_policy.consistent(
            audit.segment(mode, [0, 0], [x, y], carry, slow)[0] == cost,
            "unverifiable step",
        )
        steps += hits
    require(
        [ranges, steps] == [count["measurements"], count["steps"]],
        "incomplete geometry",
    )


def inspect(mode, k, r):
    if k == ("coverage",):
        check_geometry(mode, *r)
    else:
        g = r["geometry"]
        grid_policy.consistent("rejected" not in g, g.get("rejected", "missing trace"))
        audit.check(r["request"], r)


def accept(day, label, rows, events):
    require(
        label["plan"] == digest(list(trials.plans(day, False)))
        and label["day"] == day
        and label["rankEligible"] is False
        and not label["pilot"]
        and label["parent"] == BASES[day][1],
        "wrong plan",
    )
    require(
        all(sha((HERE / k).read_bytes()) == v for k, v in label["scripts"].items())
        and trials.NODE.name in label["scripts"],
        "different observer",
    )
    programs = {tuple(k): v for k, v in label["programs"]}
    require(len(programs) == len(label["programs"]), "duplicated program")
    modes = ("straight",) if day == "4D" else grid_policy.MODES
    packs = {mode: {} for mode in modes}
    used = set()
    for q, item in zip(trials.plans(day, False), rows, strict=True):
        mode = q["mode"]
        assembly = (mode, q["plan"], q["control"])
        used.add(assembly)
        require(
            item["input"] == q
            and item["rankEligible"] is False
            and item["edition"] == programs[assembly],
            "wrong member or policy",
        )
        pack = packs[mode]
        r = item["observation"]
        require(key(q) not in pack and "request" not in r, "duplicate trial")
        pack[key(q)] = {**r, "request": q}
        if day == "4D":
            audit.check(q, r)
    require(used == set(programs), "orphan assembly")
    if day == "2A":
        require(
            label["continued"]["observer"] == sha(continued.extend())
            and set(label["continued"]["cases"])
            == {digest(r["input"]) for r in rows if "prior" in r["observation"]},
            "missing extension",
        )
        by_grid = [
            {k for k, v in pack.items() if "prior" in v} for pack in packs.values()
        ]
        require(by_grid[0] == by_grid[1], "unpaired extra run")
    if day == "4D":
        require(not events, "unneeded grid")
        return packs, {"primary": "straight", "quarantined": {}}
    extended = {m: {**v, ("coverage",): (events[m], v)} for m, v in packs.items()}
    return packs, grid_policy.choose(extended, inspect)
