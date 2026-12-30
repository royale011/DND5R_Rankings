"""Bind corrected 2D runs to their exact requests, predecessors and continuation points."""

import json

from . import attempt_coast as coast
from . import attempt_compare as compare
from . import attempt_follow as follow
from . import attempt_receipts as delivery
from . import attempt_trials as first
from . import draw_cove_report as dice
from . import grid_policy as grid
from . import split_boundary as boundary
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, verify_bundle


def label(mode, ref, later=False):
    return f"{mode}-{int(ref)}-" + ("after" if later else "first")


def raw(root, extension, village, study):
    original = follow.original(root)
    keys = follow.selected(original)
    plan, extra = json.loads((extension / "sealed.json").read_bytes())
    require(plan == digest(follow.label()), "new continuation plan")
    series = {}
    groups = []
    for ((m, ref), (program, native, jobs, rows)), (
        mode,
        control,
        base,
        child,
        pins,
    ) in zip(original.items(), extra, strict=True):
        require((m, ref, program) == (mode, control, base), "detached continuation")
        verify_bundle(extension / child, child)
        subset = [
            q for q, r in zip(jobs, rows, strict=True) if follow.identifier(r) in keys
        ]
        aux = []
        for start, pin in zip(range(0, len(subset), 64), pins, strict=True):
            query, stored, new = json.loads(
                (extension / f"{child}-{start}.json").read_bytes()
            )
            require(
                query == digest(subset[start : start + 64])
                and stored == pin == digest(new),
                "different extended path",
            )
            aux.extend(new)
        series[label(m, ref)] = rows
        series[label(m, ref, True)] = aux
        files = json.loads((root / program / "manifest.json").read_bytes())
        updates = {
            n: v
            for n, v in json.loads(
                (extension / child / "manifest.json").read_bytes()
            ).items()
            if files.get(n) != v
        }
        groups.append(
            [
                m,
                ref,
                program,
                native,
                digest(jobs),
                digest(rows),
                files,
                child,
                digest(subset),
                digest(aux),
                updates,
            ]
        )
    receipts = delivery.read(village, groups, series)
    return {
        "plan": follow.label(),
        "groups": groups,
        "village": receipts,
        "pull": compare.read(study, groups, series),
        "rankEligible": False,
    }, series


def match(r, q, mode):
    w = q["world"]
    c = w["situation"]
    require(
        r["mode"] == mode
        and r["rankEligible"] is False
        and follow.identifier(r)
        == (q["label"], w["seed"], c["strategy"], c["rescue"], c["delay"]),
        "different opening",
    )
    return coast.scene.validate(r, q)


def check_return(before, after):
    require(
        all(
            before[k] == after[k]
            for k in (
                "seed",
                "label",
                "knowledge",
                "opening",
                "checks",
                "reach",
                "approach",
                "ready",
                "roster",
                "fire",
                "victims",
                "touch",
                "peer",
                "reference",
                "mode",
            )
        ),
        "crew or information changed before contact",
    )
    reason = follow.cause(before)
    b, a = before["battle"], after["battle"]
    if reason is None:
        require(
            {**before, "stopEvidence": {**before["stopEvidence"], "extended": True}}
            == after,
            "unrelated branch changed",
        )
        return
    original = b["combat"]
    end = a["combat"]
    require(
        after["stopEvidence"].get("extended") is True
        and original["initial"] == end["initial"]
        and original["order"] == end["order"]
        and original["tape"] == end["tape"][: len(original["tape"])]
        and b["started"] == a["started"],
        "earlier turns changed",
    )
    require(
        after["paid"][: len(before["paid"])] == before["paid"]
        and after["travel"][: len(before["travel"])] == before["travel"],
        "lost payment or traveller",
    )
    if reason == "round-limit":
        require(original["round"] == 12 and end["round"] > 12, "no actual extension")
    if reason == "stale-stability":
        require(
            all(not (x[2] and x[3]) for x in after["stopEvidence"]["people"]),
            "death remained stable",
        )
    if reason == "ongoing":
        # No new attack is granted here. The condition already attached
        # continues at the end of each victim's own turn.
        require(
            all(e[2] in ("air", "round") for e in end["tape"][len(original["tape"]) :]),
            "new hostile action substituted for automatic follow-through",
        )


def check(index, series):
    require(
        index["plan"] == follow.label() and index["rankEligible"] is False,
        "unrecognized protocol",
    )
    lookup = dice.original.restore(dice.PUBLIC)
    base = {}
    names = set()
    for k in ("first", "after"):
        for m in grid.MODES:
            for c in (False, True):
                names.add(label(m, c, k == "after"))
    names.update(delivery.name(m, c) for m in grid.MODES for c in (False, True))
    names.update(compare.name(m, c) for m in grid.MODES for c in (False, True))
    require(set(series) == names, "missing or mixed conditions")
    for (m, ref, jobs), spec in zip(first.groups(), index["groups"], strict=True):
        mode, control, stamp, native, choices, rows, files, child, _, _, updates = spec
        require(
            (m, ref) == (mode, control)
            and digest(files) == stamp
            and digest(jobs) == choices
            and digest({**files, **updates}) == child
            and set(updates)
            == {"contest_day.mjs", "contest_rounds.mjs", "contest_observer.mjs"},
            "wrong split or later edition",
        )
        subject = first.parent.trials.REF if ref else first.parent.trials.WIZARD
        info = first.parent.trials.edition.get(subject, m)
        _, p = first.aligned.address(info, ref, True)
        immutable = set(p["manifest"]) - {
            "contest_day.mjs",
            "contest_rounds.mjs",
            "contest_aid.mjs",
            "contest_observer.mjs",
            "storm.mjs",
            "storm_cove_policy.mjs",
            "harbor_check.mjs",
        }
        require(
            native == info["native"]
            and all(files[k] == p["manifest"][k] for k in immutable)
            and all(
                files[k] == sha((HERE / k).read_bytes())
                for k in (*first.parent.FILES, "draw_strike.mjs")
            ),
            "other rules changed",
        )
        data = series[label(m, ref)]
        require(
            digest(data) == rows and len(data) == len(jobs),
            "different first observation",
        )
        base[m, ref] = stamp, native, jobs, data
    keys = follow.selected(base)
    victories = delivery.roster(index, base, series)
    batches = {m: {} for m in grid.MODES}
    for spec in index["groups"]:
        m, ref, _, _, _, _, _, _, sub, seal, _ = spec
        _, _, jobs, data = base[m, ref]
        extra = series[label(m, ref, True)]
        subset = [
            q for q, r in zip(jobs, data, strict=True) if follow.identifier(r) in keys
        ]
        require(
            digest(extra) == seal
            and digest(subset) == sub
            and len(extra) == len(subset) == len(keys),
            "partial follow-up",
        )
        additional = {follow.identifier(r): r for r in extra}
        original = {
            (r["seed"], r["battle"]["strategy"]): r for r in lookup[f"{m}-{int(ref)}-1"]
        }
        for r, q in zip(data, jobs, strict=True):
            key = follow.identifier(r)
            cohort, seed, route, plan, _lag = key
            proof = match(r, q, m)
            previous = original.get((seed, route))
            if cohort == "replication":
                boundary.same_history(r, previous, courier=plan in ("courier", "stay"))
            if plan != "stay":
                boundary.same_history(
                    r, batches[m][cohort, seed, route, "stay", 6, ref][0]
                )
            if ref:
                party = batches[m][*key, False][0]
                require(
                    [x[1:] for x in r["checks"]] == [x[1:] for x in party["checks"]],
                    "independent scout shifted",
                )
            require((*key, ref) not in batches[m], "duplicate alternative")
            later = additional.pop(key, None)
            if later:
                check_return(r, later)
                alt = match(later, q, m)
            else:
                alt = None
            batches[m][*key, ref] = (
                r,
                proof,
                later,
                alt,
                victories[m, ref].pop(key, None),
            )
        require(not additional and not victories[m, ref], "orphan continuation")
    for m, ref, q, r in compare.alternatives(index, base, series):
        proof = match(r, q, m)
        cohort, seed, style, plan, lag = follow.identifier(r)
        require(
            style == "recover"
            and (cohort, seed, "pull", plan, lag, ref) not in batches[m],
            "duplicate comparison",
        )
        batches[m][cohort, seed, "pull", plan, lag, ref] = (r, proof, None, None, None)
    seen, drift = dice.scan(series, True)
    require(not drift, "offset in repeated action")
    medical = {}

    def inspect(m, k, pair):
        r, proof, extended, alt, last = pair
        medical[m, k] = coast.inspect(m, k, (r, proof))
        if extended:
            medical[m, k] = coast.inspect(m, k, (extended, alt))

        if k[2] == "pull":
            u, _, v, _, _ = batches[m][*k[:2], "recover", *k[3:]]
            compare.inspect(m, v or u, r)
        if last:
            delivery.inspect(m, extended or r, last)

    selected = grid.choose(batches, inspect)
    return selected, batches, medical, seen


def cases(index, series):
    selected, batches, medical, seen = check(index, series)
    for mode, records in batches.items():
        if mode in selected["quarantined"]:
            continue
        for k, (early, p, late, alt, last) in records.items():
            before = late or early
            row = last or before
            cohort, seed, route, plan, lag, ref = k
            who = "Ref" if ref else "Wizard"
            reason = follow.cause(early)
            checkpoint = row["stopEvidence"]
            result, pirates, stop = coast.settle(row)
            unresolved, effects = follow.air(row["battle"]["combat"])
            if unresolved:
                require(
                    stop.gap is not None and result.state == "unobserved",
                    "active effect dropped",
                )
            v = row["battle"]
            b = v["combat"]
            episode = label(mode, ref, late is not None)
            if last:
                episode = delivery.name(mode, ref)
            if route == "pull":
                episode = compare.name(mode, ref)
            current = (v["ending"] or {}).get("at")
            jewel = row["port"]["items"][1]
            boundary0 = checkpoint["boundaries"][-1] if checkpoint["boundaries"] else {}
            yield (mode, cohort, seed, f"{route}-{plan}-{lag}", ref), result, {
                "seat": who,
                **compare.resources(row),
                "deferAt": (checkpoint.get("deferred") or {}).get("at"),
                "brought": any(z[2] == "draw-sapphire" for z in jewel["custody"]),
                "taken": jewel["taken"] is not None,
                "departed": all(
                    x["departure"] is not None for x in row["port"]["items"]
                ),
                "condition": coast.classify(row),
                "at": stop.at,
                "ended": current,
                "world": checkpoint["at"],
                "active": sum(m.able is True for m in stop.members),
                "outside": len(boundary.external(row)),
                "dead": sum(m.dead for m in stop.members),
                "stable": sum(m.stable for m in stop.members),
                "rolling": sum(m.unresolved for m in stop.members),
                "rescueReady": stop.relief,
                "delivered": int(row["vane"] is True),
                "enRoute": len(boundary0.get("travelling", [])),
                "beforeReturn": coast.classify(before),
                "partial": int(bool(checkpoint.get("partial"))),
                "stranded": sum(
                    bool(m.hp) and m.location not in boundary.SHELTER
                    for m in stop.members
                ),
                "beforeDeaths": sum(m[2] for m in early["stopEvidence"]["people"]),
                "crew": "|".join(
                    f"{m.name}@{m.location}="
                    + (
                        "D"
                        if m.dead
                        else "S" if m.stable else "U" if not m.hp else str(m.hp)
                    )
                    for m in stop.members
                ),
                "pirLow": pirates[0],
                "pirHigh": pirates[1],
                "rounds": b["round"] if b else 0,
                "early": coast.classify(early),
                "extended": int(late is not None),
                "why": reason,
                "losses": len(effects),
                "remainingAir": len(unresolved),
                "attemptedBeforeDeath": medical[mode, k],
                "jumps": len((alt or p)["jumps"]),
                "heals": sum(e["key"] == "heal" for e in row["relief"]["ledger"]),
                "payment": sum(bool(e[3]) for e in row["paid"]) + len(v["shields"]),
                "trace": digest(row),
                "episode": episode,
            }, selected, seen
