"""Pair the frozen ordinary road histories with first-visit suffixes.

A second implementation checks clock, payments, d4, movement and targeting.
The unchanged copy is also compared byte for byte with the original trace.
"""

import json

from . import branch_origin as origin
from . import branch_replay as shots
from . import branch_roads as trial
from . import branch_verify as verify
from . import grid_policy
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle


def match(tag, x):
    q = x["q"]
    return tag.split("-")[-1], q["level"], q["grid"], q["seed"], q.get("d4", 0)


def floor(folder, code):
    root = folder / "programs" / code
    verify_bundle(root, code)
    data = json.loads((root / "adventure/ambush-binding.json").read_bytes())
    return {tuple(p) for p in data["floor"]["h8"]}


def exact_join(free, forced):
    a = verify.guards.wave(free)
    b = verify.guards.wave(forced)
    before = verify.guards.op(free)
    after = verify.guards.op(forced)
    cut = next(i for i, e in enumerate(before["log"]) if e["type"] == "investigate")
    require(
        a["asked"] == b["rolled"]
        and a["asked"] != b["asked"]
        and before["pack"]["alarm"] == after["pack"]["alarm"]
        and before["log"][:cut] == after["log"][:cut],
        "rewritten pre-investigation play",
    )


def batch(label, group, code, folder, meta):
    require(label not in meta["blocks"] and group, "missing or repeated group")
    area = floor(folder, code)
    by = {mode: {} for mode in grid_policy.MODES}
    for x in group:
        q = x["q"]
        key = (q["level"], q["seed"], q.get("d4", 0), q.get("trialCopy", 0))
        m = q["grid"]
        require(key not in by[m], "duplicate seed/face/continuation")
        by[m][key] = x
    keys = sorted(set.union(*[set(r) for r in by.values()]))
    # Arrival itself may differ across grids. A missing branch may only be
    # absent because the complete paired enrollment did not reach it.
    meta["geometry"][label] = grid_policy.choose(
        {m: {k: rows.get(k) for k in keys} for m, rows in by.items()},
        lambda m, k, x: verify.check_map(m, area, x),
    )
    meta["blocks"][label] = [len(group), digest(group)]


def original(home, work, meta):
    codes = trial.anchor(home)
    prior = trial.prior.public()
    groups = trial.cases(trial.inputs())
    header = load(work / "roads", "frozen")
    require(
        digest(header)
        == digest(
            {
                "protocol": trial.PLAN,
                "programs": codes,
                "requests": digest(list(groups.items())),
            }
        ),
        "different baseline plan",
    )
    meta["baseline"] = header
    for k in trial.pool.KEYS:
        main = []
        for phase in ("aid", "faces"):
            tag = phase + "-" + k
            old = load(home / "pool", tag)
            require(
                prior["batches"]["pool/" + tag] == [len(old), digest(old)],
                "wrong parent",
            )
            rows = load(work / "roads", tag)
            qs = (
                groups[k]
                if phase == "aid"
                else [q for x in main for q in trial.pool.complement(x)]
            )
            require([x["q"] for x in rows] == qs, "unbalanced sample")
            if phase == "aid":
                main = rows
    side = {}
    for tag, rows in shots.streams(home, work, 0, trial.END):
        batch("base/" + tag, rows, codes[tag], home / "pool", meta)
        for x in rows:
            index = match(tag, x)
            if index[-1]:
                exact_join(side[index[:-1]], x)
            else:
                side[index[:-1]] = x
            yield verify.measure(x, tag)


def audit_arm(
    tag, node, group, folder, code, meta, *, copies=trial.SIZES[-1], section="pilot"
):
    qs = shots.requests(group, node, copies)
    if not qs:
        return
    title = node + "-" + tag
    data = load(folder, title)
    require([x["q"] for x in data] == qs, "wrong number of children or treatment")
    batch(section + "/" + title, data, code[tag], folder, meta)
    roots = {match(tag, x): x for x in group}
    for x in data:
        q = x["q"]
        j = q["trialCopy"]
        verify.prefix(x, roots[match(tag, x)], node)
        yield verify.measure(x, tag, node, j)
    if node != "post":
        return
    extension = [(x, q) for x in data for q in trial.pool.complement(x)]
    if not extension:
        return
    others = load(folder, title + "-more")
    require([y["q"] for y in others] == [q for _, q in extension], "missing d4 outcome")
    batch(
        section + "/" + title + "-more",
        others,
        code[tag.replace("aid-", "faces-")],
        folder,
        meta,
    )
    identities = origin.proof(folder.parent, tag.split("-")[-1])
    for y, (x, q) in zip(others, extension, strict=True):
        j = q["trialCopy"]
        stamps = identities[q["level"], q["seed"], q["grid"]]
        for trial_row, version in ((x, "before"), (y, "forced")):
            mark = trial_row["repeatAudit"]
            require(
                mark["origin"] == stamps[version]
                and mark["rd"] == stamps["rd"]
                and mark["at"] == stamps["at"],
                "unmatched program or pre-branch draw",
            )
        require(
            x["road"] == y["road"] and x["look"] == y["look"],
            "different branch history",
        )
        exact_join(x, y)
        if x["cargo"] and x["cargo"] < y["repeatAudit"]["at"]:
            require(x["cargo"] == y["cargo"], "unpaid or changed cargo")
        # Retain both stamps in the crosswalk. Collapse only after the
        # complete histories have been reproduced with both document IDs.
        yield verify.measure(y, tag, node, j) | {"prefix": stamps["before"]}


def pilot(home, work, meta):
    folder = work / "pilot"
    # Recheck the generating patch and all sealed runtime files.
    codes = shots.bind(home, folder)
    meta["programs"] = codes
    meta["inspect"] = origin.bind(work, work / "origins")
    meta["crosswalk"] = {k: digest(load(work / "origins", k)) for k in trial.pool.KEYS}
    for tag, group in shots.streams(home, work, 0, trial.DEVELOP):
        for node in trial.NODES:
            yield from audit_arm(tag, node, group, folder, codes, meta)


def collect(home, work):
    meta = {"geometry": {}, "blocks": {}}
    base = list(original(home, work, meta))
    repeats = list(pilot(home, work, meta))
    return base, repeats, meta
