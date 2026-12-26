"""Count people at safety, confirmed deaths, both items installed, and actual payments.
Initiative sensitivity is conditional on the *same* opening. It never multiplies cases.
"""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from . import draw_cove_report as rolls
from . import grid_policy as grid
from . import shuttle_check as audit
from . import shuttle_index as inputs
from . import shuttle_order as order
from . import shuttle_trials as day
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = day.parent.PUBLIC.parent / "shuttle-20261215"


def review(m, key, item):
    q, r, base = item
    _seed, plan, die = key
    if plan == "unconfirmed" or plan.startswith("open-"):
        # A byte-level comparison to the independently replayed route follows
        # the disclosure check. Its physical trace is audited exactly once.
        return
    if plan == "hold":
        day.parent.playback(m, q, r)
        return
    cut, _, _, _ = audit.starting(r, base, m, die)
    audit.travel(r, m)
    visits = audit.check_clock(r, m)
    audit.check_plan(r, visits)
    audit.check_room(r, base, cut, visits, m)
    audit.cargo(r, base)


def group(r, dead):
    if r["label"] == "guard-check":
        return "confirmation"
    if r["label"] == "shuttle-check":
        return "additional"
    return "earlier-dead" if dead else "original"


def policy(initiative, known):
    """Only an explicitly disclosed, complete turn list is admitted here.
    A marker for the guard, not a participant's future action, starts the interval."""
    expected = {*audit.MONSTERS, *audit.CREW, audit.W, audit.G}
    if not known or len(initiative) != len(expected) or set(initiative) != expected:
        return "hold"
    start = initiative.index(audit.G) + 1
    later = (initiative * 2)[start:]
    return (
        "hold" if set(later[: later.index(audit.W)]) & set(audit.MONSTERS) else "signal"
    )


def notice(control, published):
    """An explicit open list can include an opponent after its first full turn.
    A shared clock alone never supplies order to a split party."""
    full = control["battle"]["combat"]["tape"]
    stop = next(i for i, t in enumerate(full) if t[2:4] == ["split", "cove"])
    acted = {v[1] for v in full[:stop]}
    available = published and full[stop][0] >= 2 and set(audit.MONSTERS) <= acted
    sequence = audit.turns(control) if available else []
    roles = {
        "cleric": "guard",
        "wizard": "second",
        "warlock": "pilot",
        "rogue": "guide",
    }
    roster = [roles.get(k, k) for k in sequence if not k.startswith("mantle-")]
    if available:
        roster.insert(sequence.index("mantle-0"), "Darkmantles")
    return {
        "at": audit.jumps(control)[1]["at"],
        "view": {"source": "published", "sequence": roster} if available else None,
        "choice": policy(sequence, available),
    }


def match_decision(plan, seed, rows):
    _, r, base = rows[seed, plan, None]
    receipt = notice(base, plan.startswith("open-"))
    route = plan.removeprefix("open-") if receipt["choice"] == "signal" else "hold"
    expected = dict(rows[seed, route, None][1])
    expected["shuttle"] = {**expected["shuttle"], "plan": "secure", "notice": receipt}
    if route == "hold":
        expected.update(cue=None, opportunities=[])
    require(r == expected, "action cannot be justified by the shared order")
    return route


def facts(r, base):
    cut, other, _, dead = audit.signal_point(base)
    first = audit.jumps(base)[1]["ids"][1]
    left = r["slots"][0][5][4]
    home, lost = day.parent.rescue.outcome(r)
    was, prior = day.parent.rescue.outcome(base)
    w = audit.W
    g = audit.G
    x = r["shuttle"]
    visits = x["dock"] or r["shore"]["rescue"]
    tape = r["battle"]["combat"]["tape"]
    first_return = audit.jumps(r)[1]["at"]
    index = next(
        (i for i, v in enumerate(tape) if i > cut and v[2] == "rejoined"), None
    )
    death = False
    if index is not None:
        n = tape[index][0] + int(not r.get("cue", {}).get("signal", {}).get("earlier"))
        death = any(e[:4] == [n, w, "death", w] for e in tape[index + 1 :])
    entered = index is not None
    hp = base["rally"]["first"]["ability"]["hp"]
    require(r["slots"][0][0] == w and left in (0, 1, 2), "different reserve")
    return {
        "n": 1,
        "departedDead": int(dead),
        "full": int(hp == 62),
        "entered": int(entered),
        "usedOne": int(left == 1),
        "usedBoth": int(left == 0),
        "saveDue": int(death),
        "fullSave": int(hp == 62 and death),
        "firstSafe": int(first in home),
        "secondBrought": int(len(x["landings"]) == 2),
        "secondSafe": int(other in home),
        "secondDead": int(other in lost),
        "wizardSafe": int(w in home),
        "wizardDead": int(w in lost),
        "guardCare": int(any(e["by"] == g and e["kind"] == "medicine" for e in visits)),
        "wizardCare": int(
            any(e["by"] == w and e["kind"] == "medicine" for e in visits)
        ),
        "handed": int(bool(x.get("given"))),
        "guardCourier": int(any(a[0] == g for a in r["road"])),
        "guardBoth": int(
            all(v["by"] == g and v["mounted"] is not None for v in r["port"]["items"])
        ),
        "installed": int(r["vane"] is True),
        "unknown": int(r["vane"] is None),
        "gained": int(r["vane"] is True and base["vane"] is not True),
        "missed": int(r["vane"] is not True and base["vane"] is True),
        "dead": len(lost),
        "safe": len(home),
        "moreSafe": len(home - was),
        "fewerSafe": len(was - home),
        "moreDead": len(lost - prior),
        "fewerDead": len(prior - lost),
        "missing": 4 - len(lost) - len(home),
        "fifths": 2 - left,
        "secondsToEntry": (audit.jumps(r)[2]["at"] - first_return if entered else 0),
    }


def population(mode, rows):
    """Include every control, even a missed approach or an unobserved casualty.
    Choice uses only the credited operation and one stipulated public turn order.
    """
    by = defaultdict(Counter)
    for (seed, arm, die), (_, base, _) in rows.items():
        if arm != "hold":
            continue
        trial = (
            "new512"
            if base["label"] == "guard-check"
            else "new128" if base["label"] == "shuttle-check" else "prior384"
        )
        allowed = day.terms(base)
        initial, prior = day.parent.rescue.outcome(base)
        for plan in (
            "hold",
            "secure",
            "signal",
            "hostile",
            "unconfirmed",
            "open-signal",
            "open-hostile",
        ):
            _, r, _ = rows[seed, plan if allowed else "hold", die]
            go = bool(r["shuttle"]["terms"])
            home, dead = day.parent.rescue.outcome(r)
            by[trial, plan].update(
                n=1,
                volunteers=int(allowed),
                returning=int(go),
                installed=int(r["vane"] is True),
                unknown=int(r["vane"] is None),
                safe=len(home),
                dead=len(dead),
                missing=4 - len(home) - len(dead),
                gained=len(home - initial),
                lost=len(initial - home),
                safeDelta=len(home) - len(initial),
                deathDelta=len(dead) - len(prior),
                fifths=2 - r["slots"][0][5][4] if go else 0,
            )
    return [
        dict(grid=mode, panel=trial, plan=plan, **data)
        for (trial, plan), data in sorted(by.items())
    ]


def natural(mode, rows):
    tally = defaultdict(Counter)
    detail = []
    for (seed, arm, die), (_, r, base) in rows.items():
        if die is not None or not day.terms(base):
            continue
        v = facts(r, base)
        panel = group(base, v["departedDead"])
        status = "exposed" if audit.enemy_turn(base) else "gap"
        decision = arm.startswith("open-") or arm == "unconfirmed"
        route = match_decision(arm, seed, rows) if decision else arm
        for key in ("all", status):
            tally[mode, panel, key, arm].update(v)
        detail.append(
            dict(
                grid=mode,
                panel=panel,
                seed=seed,
                window=status,
                plan=arm,
                executed=route,
                **v,
                trace=digest(r),
                control=digest(base)
            )
        )
    return detail, [
        dict(grid=m, panel=p, window=w, plan=a, **counts)
        for (m, p, w, a), counts in sorted(tally.items())
    ]


def variation(mode, rows):
    # Compare both possible windows in a single seed. Average *within*
    # each window over legal faces, then take each comparable seed once.
    detail = []
    impacts = []
    for (seed, arm, die), (_, base, _) in rows.items():
        if arm != "hold" or not day.terms(base):
            continue
        panel = group(base, audit.signal_point(base)[3])
        old = audit.face(seed, "guard")
        for test in order.OPTIONS:
            by = defaultdict(list)
            for seat, guard, faces, same in order.seats(base):
                item = rows[seed, test, guard][1]
                prior = rows[seed, test, None][1]
                if guard == old:
                    require(item == prior, "guard replay drift")
                v = facts(item, base)
                window = "exposed" if audit.enemy_turn(item) else "gap"
                detail.append(
                    dict(
                        grid=mode,
                        panel=panel,
                        seed=seed,
                        plan=test,
                        seat=seat,
                        die=guard,
                        firstDie=min(faces),
                        lastDie=max(faces),
                        weight=len(faces),
                        samePartyOrder=int(same),
                        original=int(guard == old),
                        window=window,
                        **v,
                        trace=digest(item)
                    )
                )
                for subset in (["all", "same"] if same else ["all"]):
                    by[subset, window].append((len(faces), v))
            for subset in ("all", "same"):

                def average(z, k):
                    return Fraction(sum(w * t[k] for w, t in z), sum(w for w, t in z))

                short = by[subset, "gap"]
                long = by[subset, "exposed"]
                if not (short and long):
                    continue
                impacts.append(
                    dict(
                        grid=mode,
                        panel=panel,
                        seed=seed,
                        plan=test,
                        subset=subset,
                        **{
                            k: average(short, k) - average(long, k)
                            for k in (
                                "firstSafe",
                                "secondSafe",
                                "wizardSafe",
                                "wizardDead",
                                "safe",
                                "dead",
                                "installed",
                                "fifths",
                            )
                        }
                    )
                )
    return detail, impacts


def render(index, series):
    batches = inputs.pair(index, series)
    draws, drift = rolls.scan(series, True)
    require(not drift, "displaced attacks")
    selected = grid.choose(batches, review)
    cases = []
    totals = []
    varied = []
    differences = []
    full = []
    for mode, rows in batches.items():
        if mode in selected["quarantined"]:
            continue
        full.extend(population(mode, rows))
        a, b = natural(mode, rows)
        cases.extend(a)
        totals.extend(b)
        d, e = variation(mode, rows)
        varied.extend(d)
        differences.extend(e)
    out = {
        **day.archive.collect(series),
        "inputs.json": encode(index),
        "cases.csv": csv(cases),
        "summary.csv": csv(totals),
        "openings.csv": csv(full),
        "guard.csv": csv(varied),
        "paired.csv": csv(differences),
    }
    out["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": selected,
            "draws": draws,
            "openings": {
                m: sum(k[1] == "hold" for k in rows) for m, rows in batches.items()
            },
            "triggered": {
                m: sum(k[1] == "hold" and day.terms(v[1]) for k, v in rows.items())
                for m, rows in batches.items()
            },
            "counts": {
                name: sum(
                    len(block)
                    for k, block in series.items()
                    if k.startswith(name + "-")
                )
                for name in index["protocol"]
            },
            "programs": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "shuttle_report.py",
                    "shuttle_check.py",
                    "shuttle_index.py",
                    "grid_policy.py",
                    "shore_cargo_report.py",
                    "draw_cove_report.py",
                )
            },
            "files": {name: sha(v) for name, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    required = render(
        json.loads((path / "inputs.json").read_bytes()), day.archive.restore(path)
    )
    require(
        set(required) == {t.name for t in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in required.items()),
        "changed result",
    )
    return json.loads(required["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=6, type=Path)
    args = p.parse_args()
    if args.generate:
        *raw, out = args.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh external output required",
        )
        files = render(*inputs.read(*raw))
        for n, v in files.items():
            write(out / n, v)
        meta = json.loads(files["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["counts"], meta["triggered"])
