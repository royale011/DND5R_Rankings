"""Only promote measured continuations under the new rest key. Check the equivalent paths."""

import tempfile
from collections import Counter
from pathlib import Path

from . import junction_audit as audit
from . import junction_clock as clock
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle


def identity(x):
    return clock.stage.run.TRIAL.addr(x)


def before_den_rest(x):
    # The shared registry keeps later summit initiatives in the same array.
    # H8 is reached only after the recovery under test.
    c = x["checkpoint"]
    return {**c, "initiative": [t for t in c["initiative"] if t["room"] in ("road", "h6")]}


def short(x):
    return [e for e in x["addressed"] if e[9] == "short"]


def history(x):
    return {tuple(r[6:]): r[5] for r in short(x) if r[6] == "rest/h6"}


def replace(archive, day, folder, api, obs, bank, info):
    signed = api.parent.public()
    source = info["programs"]
    details = []
    stamps = []
    rests = []
    checks = {}
    revised = {}
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for arm in clock.ARMS:
            root = clock.source(archive, day, arm)
            codes = load(folder, arm + "-links")
            parents = load(root, "links")
            approved = (
                signed["camp" if arm == "camp" else "exit"]
                if arm in clock.UPSTREAM
                else source["care" if arm == "late" else arm]
            )
            require(approved == parents and codes.keys() == parents.keys(), "unbound rest program")
            for k, v in codes.items():
                verify_bundle(folder / "programs" / v, v)
                require(clock.build(Path(tmp), root / "programs" / parents[k]).name == v, "different clock")
            revised[arm] = codes
    for side in api.run.SIDES:
        keys = {k[1:] for k in obs if k[0] == side}
        previous_camp = {}
        prepared = {}
        for arm in clock.ARMS:
            before = clock.rows(archive, day, arm, side, signed)
            fresh = api.raw(folder, arm + "-" + side, info["runs"], "clock/" + arm + "-" + side)
            require([v["q"] for v in fresh] == [v["q"] for v in before if clock.needed(v)], "unmeasured rest")
            by = {identity(v): v for v in fresh}
            require(len(by) == len(fresh), "duplicate recovery")
            groups = {m: {(l, s): None for l, s, r in keys if r == m} for m in api.grid.MODES}
            summary = Counter()
            for x in before:
                k = identity(x)
                l, s, m = k
                y = by.get(k, x)
                swapped = y is not x
                require(swapped == clock.needed(x), "unproved reuse")
                groups[m][k[:2]] = y
                require(y["checkpoint"].get("clear") == x["checkpoint"].get("clear"), "different road")
                if arm not in ("care", "late"):
                    require(
                        x["first"] == y["first"]
                        and x["combat"] == y["combat"]
                        and before_den_rest(x) == before_den_rest(y)
                        and x["reply"] == y["reply"]
                        and x["front"] == y["front"],
                        "intervention reached earlier encounter",
                    )
                else:
                    require(
                        x["haul"]["pitCare"]["initial"] == y["haul"]["pitCare"]["initial"],
                        "differing pre-injury state",
                    )
                raw = [t for t in short(y) if t[6] == "rest"]
                pre = [t for t in short(x) if t[6] == "rest"][: len(raw)]
                require(raw == pre, "changed earlier recovery")
                for t in short(y):
                    require(t[6] in ("rest", "rest/h6", "rest/pit"), "unknown recovery")
                    if t[6] == "rest/h6":
                        require(any(v["type"] == "short-rest" for v in y["log"]), "early den expenditure")
                    if t[6] == "rest/pit":
                        require("from" in y["haul"]["pitCare"], "missing emergency stop")
                if arm in ("care", "late"):
                    prev = prepared[k]
                    detail = audit.after_fall(y, prev, side)
                    details.append(api.scene_row(prev, y, side))
                else:
                    detail = audit.audit.inspect(y, side, camp=arm in ("camp", "regroup"))
                row = api.parent.project(y, side, arm, detail)
                if arm != "late":
                    bank[side, "direct" if arm == "care" else arm, *k] = api.brief(row)
                if arm == "pursue" and not y["checkpoint"].get("escort", {}).get("passed"):
                    bank[side, "unled", *k] = api.brief(row)
                if arm in ("camp", "regroup"):
                    h = x["checkpoint"]
                    if h["openH6"]:
                        preconditions = digest([h["ready"], h["arrival"], x["first"], x["combat"]])
                        if arm == "camp":
                            previous_camp[k] = (
                                preconditions,
                                x["delivered"],
                                y["delivered"],
                                y["remaining"],
                                history(y),
                                y["reason"],
                                y["goals"],
                            )
                        else:
                            snap, old, corrected, life, faces, reason, goals = previous_camp[k]
                            require(
                                snap == preconditions
                                and history(y) == faces
                                and corrected == y["delivered"]
                                and life == y["remaining"]
                                and reason == y["reason"]
                                and goals == y["goals"],
                                "equivalent campaign diverged",
                            )
                            rests.append(
                                {
                                    "level": l,
                                    "seed": s,
                                    "grid": m,
                                    "side": side,
                                    "oldChange": int(old != x["delivered"]),
                                    "currentChange": int(corrected != y["delivered"]),
                                    "matched": len(faces),
                                    "state": snap,
                                }
                            )
                summary.update(
                    executed=int(swapped),
                    changed=int(x["delivered"] != y["delivered"]),
                    deadChanged=int([p[2] for p in x["remaining"]] != [p[2] for p in y["remaining"]]),
                )
            if arm == "direct":
                prepared = {identity(x): x for x in load(day / "direct", side) if api.kit.affected(x)}
            if arm == "regroup":
                require(set(previous_camp) == {identity(x) for x in before}, "missing long rest")
            checks[arm + "-" + side] = api.grid.choose(groups, audit.audit.geometry)
            stamps.append({"arm": arm, "side": side, "n": len(before), **summary})
            print(side, arm, len(fresh), flush=True)
            del before, by, fresh, groups
    for (side, l, s, m), (o, choices) in obs.items():
        for name in ("news", "signs"):
            old = api.plan(name, o, choices)
            bank[side, name, l, s, m] = bank[side, "deliver" if old == "lost" else old, l, s, m]
    info["executed"] = sum(n for n, h in info["runs"].values())
    info.update(clock=revised, siteAudit=checks, primary=api.parent.prior.primary(info, checks))
    return details, stamps, rests
