"""Fresh inputs for all level-13 hands. Compare conditional actions, not scores."""

from __future__ import annotations
from pathlib import Path
import os, sys, json, gzip, hashlib, multiprocessing, zlib
from collections import Counter
from contextlib import ExitStack
from tools.adventure_newcomer.defence import shield
from unittest.mock import patch
from time import perf_counter_ns as now
from strength.adventure import (
    light_patrol,
    volunteer_rescue as patrol,
    fort_units,
    roles_defence,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.physical_workers import physical_cpus
from stage_opening import SUB
from caster13 import admitted
from power_grants import check as check_powers

ACTORS = ("Ref", "Fighter", SUB[0], "Cleric", SUB[1], "Wizard", SUB[2])
BOTH = ("square", "alternating")
CONFIG = None


def read(path):
    return json.loads(path.read_bytes())


def schedule(src):
    b = patrol.base
    jobs, opt, panels, cost = b.timing.load(
        [src / n for n in b.tr.NAMES], src / "health", "whole"
    )
    selected = {k[0]: (k, v) for k, v in jobs if k[0] in {*ACTORS, *opt}}
    require(len(selected) == 17, "base and subjects")
    baggage = {}
    for name, (identity, bundle) in selected.items():
        options = tuple(
            (p, w, patrol.led.crew.named.single(name, p)) for p, w in bundle
        )
        require(sum(row[1] for row in options) == 10**12, "weights")
        baggage[name] = options
    maps, info = patrol.model.paths()
    require(not info["quarantined"], "geometry")
    return (selected, opt, panels, cost), baggage, maps, patrol.model.fresh()


def stamp(x):
    return hashlib.sha256(repr(x).encode()).hexdigest()


def inputs_seal(src):
    # Conservative for shared rules. A change to even one external option
    # disables this whole-trial reuse. Specific local toggles are bound below.
    from strength.storage import ROOT
    from tools.adventure_newcomer import defence
    import subprocess

    root = ROOT / "5etools-src"

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True
        ).strip()

    require(not git("status", "--porcelain", "--untracked-files=no"), "dirty inputs")
    items = []
    here = Path(__file__).parent
    for base in (src, ROOT / "strength/adventure", here):
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if base == here and p.name not in (
                "caster13.py",
                "power_grants.py",
                "rotate13.py",
                "stage_opening.py",
            ):
                continue
            if base != src and p.suffix not in (".py", ".json", ".mjs", ".inc"):
                continue
            items.append(
                (str(p.relative_to(base)), hashlib.sha256(p.read_bytes()).hexdigest())
            )
    return digest(
        [
            sys.version,
            git("rev-parse", "HEAD"),
            items,
            hashlib.sha256(Path(defence.__file__).read_bytes()).hexdigest(),
            "whole",
            "respond",
            "live",
            "unfiltered",
            "both-waves",
            BOTH,
        ]
    )


def binding(seal, case, seat, pre, option):
    return digest([seal, case, seat, pre, option])


def load_saved(folder, i, proof):
    # Read only the independent controls, never target outcomes for a new entry.
    if not folder:
        return {}
    try:
        data = json.loads(gzip.decompress((folder / f"{i}.gz").read_bytes()))
        if (
            proof.get(str(i)) == data["proof"] == digest(data["batch"])
            and data["batch"][0] == i
        ):
            return {tuple(r[:5]): r for r in data["batch"][-1]}
    except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError, zlib.error):
        pass
    return {}


def common_scope(variant, name):
    return (
        "defense" if variant in {"edit", "editFull"} and name == SUB[0] else "original"
    )


def play(input, choices, paths, case, actors, variant, seal="", saved=None):
    jobs, opt, boards, cost = input
    seed, order, trio = case
    team, slot = patrol.base.groups.crew(case, opt)
    bags = [None] * 4
    rnd = patrol.base.timing.base.Stream(seed)
    for i, n in enumerate(order):
        if n:
            name = trio[n - 1]
            idx = rnd.number(f"opening/{i}", 10**12)
            for card, weight, bag in choices[name]:
                if idx <= weight:
                    require(card == team[i], "wrong companion")
                    bags[i] = bag
                    break
                idx -= weight
    meter = Counter()
    plays = []
    actions = []
    saved = saved or {}
    events = Counter()
    prior = roles_defence.Defence.event

    def note(g, who, name, *args, **kw):
        actions.append(("event", who.i, name))
        if who.i == slot:
            events[name] += 1
        return prior(g, who, name, *args, **kw)

    old = fort_units.Body.pay

    def pay(who, key, minimum, *, up=False):
        value = old(who, key, minimum, up=up)
        if value:
            if key == "Mage Armor":
                require(
                    sum(k == "Mage Armor" for k, _ in who.used) == 1, "double charge"
                )
            actions.append(("slot", who.i, key, value, type(who).__name__))
        return value

    debit0 = fort_units.Body.debit

    def debit(who, key, n=1):
        debit0(who, key, n)
        actions.append(("debit", who.i, key, n))

    with ExitStack() as stack:
        stack.enter_context(patch.object(fort_units.Body, "debit", debit))
        if variant in ("edit", "editFull"):
            stack.enter_context(shield())
        stack.enter_context(admitted(actions.append))
        stack.enter_context(patch.object(roles_defence.Defence, "event", note))
        stack.enter_context(patch.object(fort_units.Body, "pay", pay))
        for name in actors:
            if name not in ACTORS:
                raise ValueError("seat")
            key = jobs[name][0]
            for j, (candidate, weight, gear) in enumerate(choices[name]):
                team[slot] = candidate
                bags[slot] = gear
                shipment = patrol.led.kits.provision(tuple(bags))
                require(shipment.owners() is not None, "unfunded")
                pre = stamp((tuple(team), tuple(bags), slot, shipment))
                tag = common_scope(variant, name)
                if tag == "defense":
                    require(
                        key[0] == SUB[0] and candidate.school == "Champion",
                        "style cohort",
                    )
                for mode in BOTH:
                    for task in ("station", "colossus"):
                        identity = (name, j, weight, mode, task)
                        ticket = binding(seal, case, identity, pre, tag)
                        old_row = saved.get(identity)
                        if old_row is not None and old_row[5] == ticket:
                            meter["hit", task] += 1
                            require(tuple(old_row[:5]) == identity, "not this seat")
                            check_powers(
                                name,
                                slot,
                                old_row[8],
                                profile=j,
                                share=weight,
                                card=candidate,
                            )
                            plays.append(old_row)
                            continue
                        events.clear()
                        actions.clear()
                        begin = now()
                        if task == "station":
                            result = patrol.attempt(
                                tuple(team),
                                slot,
                                seed,
                                mode,
                                key,
                                cost,
                                boards[mode],
                                shipment,
                                "respond",
                            )
                        else:
                            result = [
                                None,
                                patrol.led.crew.probe(
                                    key,
                                    tuple(team),
                                    slot,
                                    seed,
                                    mode,
                                    boards[mode],
                                    cost,
                                    paths[mode],
                                    task,
                                    shipment,
                                    "live",
                                ),
                            ]
                        check_powers(name, slot, actions, card=candidate)
                        meter[name, task] += now() - begin
                        plays.append(
                            [
                                name,
                                j,
                                weight,
                                mode,
                                task,
                                ticket,
                                result,
                                dict(events),
                                list(actions),
                            ]
                        )
    return plays, meter


def part(index, picks, folder, cpus, variant, actors, seal, prior, manifests):
    os.sched_setaffinity(0, {cpus[index]})
    schedule, bags, maps, cases = CONFIG
    total = Counter()
    proofs = {}
    started = now()
    with light_patrol.lean(schedule) as adapted:
        initialized = now()
        for i in picks:
            case = cases[i]
            current = now()
            cache = load_saved(prior, i, manifests)
            total["timing", "load"] += now() - current
            rows, counters = play(
                adapted, bags, maps, case, actors, variant, seal, cache
            )
            total.update(counters)
            data = [i, case, rows]
            proofs[str(i)] = digest(data)
            payload = encode(dict(batch=data, proof=proofs[str(i)], ns=now() - current))
            dest = folder / f"{i}.gz"
            tmp = folder / f"{i}.part"
            with tmp.open("xb") as f:
                f.write(gzip.compress(payload, 1, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(tmp.read_bytes()) == payload, "incomplete")
            tmp.rename(dest)
    return (
        index,
        initialized - started,
        now() - initialized,
        [[*k, n] for k, n in total.items()],
        proofs,
    )


def run(src, folder, variant, prior=None):
    global CONFIG
    require(folder.resolve().is_relative_to("/tmp") and not folder.exists(), "fresh")
    folder.mkdir()
    start = now()
    seal = inputs_seal(src)
    CONFIG = schedule(src)
    ready = now()
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 8, "capacity")
    expected = [len(CONFIG[1][name]) for name in ACTORS]
    require(expected == [1, 1, 1, 8, 8, 8, 8], ("profile count", expected))
    views = {
        "pilot": ACTORS,
        "controls": ACTORS[:3],
        "pair": ACTORS[:2],
        "increment": ACTORS[:3],
        "edit": ACTORS[:3],
        "editFull": ACTORS[:3],
        "cleric": ACTORS[3:5],
        "wizard": ACTORS[5:],
        "life": [SUB[1]],
        "evoker": [SUB[2]],
        "fighter": [SUB[0]],
        "others": ACTORS[3:],
        "all": ACTORS,
    }
    actors = views[variant]
    known = {}
    if prior is not None:
        data = read(prior / "timing.json")
        require(variant in ("increment", "edit"), "illegal reuse")
        require(
            data["actors"] == list(ACTORS[: 2 if variant == "increment" else 3]),
            "wrong baseline",
        )
        if data["epoch"] == seal:
            known = {k: v for row in data["records"] for k, v in row[-1].items()}
    positions = list(range(0, 572, 26)) if variant == "pilot" else list(range(572))
    with multiprocessing.get_context("fork").Pool(len(cpus)) as pool:
        reports = pool.starmap(
            part,
            [
                (
                    i,
                    positions[i :: len(cpus)],
                    folder,
                    cpus,
                    variant,
                    actors,
                    seal,
                    prior,
                    known,
                )
                for i in range(len(cpus))
            ],
        )
    (folder / "timing.json").write_bytes(
        encode(
            dict(
                actors=actors,
                variant=variant,
                epoch=seal,
                at=start,
                setup=ready - start,
                groups=expected,
                records=reports,
                positions=positions,
                wall=now() - start,
                rankEligible=False,
            )
        )
    )
    print(expected, round((now() - start) / 1e9, 3), flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        Path(sys.argv[4]) if len(sys.argv) > 4 else None,
    )
