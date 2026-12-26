"""Same route to the fort, different precommitted policies. No score optimisation."""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import secure_cases as study
from . import secure_day as prior_day
from . import secure_features as more
from . import secure_hold as prior
from . import secure_portal as portal
from . import timely_station as test
from .chain_catalog import require
from .live_pilot import sha
from .roles_loadout import Member, choose
from .station_trials import dispatch

FRESH = (932231, 932239)
TRAITS = ("first", "standard", "last")
FIELDS = (
    "safe",
    "dead",
    "joined",
    "slots",
    "active",
    "attempt",
    "home",
    "slot",
    "spentScroll",
    "interrupted",
    "when",
    "actor",
    "travellers",
    "pendingAtDeparture",
    "decisions",
    "walkForAid",
    "failedApproach",
    "interruptedAid",
)
base = study.base


def cases(dataset):
    if dataset == "check":
        return base.cases("check")
    if dataset == "whole":
        return base.cases("whole")
    if dataset == "old":
        return list(prior.cases())
    require(dataset == "new", "unknown panel")
    t = base.trials
    rows = []
    for b in FRESH:
        for j, trio in enumerate(t.cycle.sequence(b)):
            if j % 24 == 0:
                orders = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"aid/{j}")
            rows.append((b * 10000 + j, orders[j % 24], trio))
    return rows


def path(crew, forms, hero, seed, mode, panel, cost, extra):
    if not extra:
        return study.path(crew, forms, hero, seed, mode, panel, cost, Member)
    g = more.Trail(crew, seed, mode, panel)
    for i, card in enumerate(crew):
        g.party[i] = Member(i, g.party[i].pos, card, cost[base.profile.key(card)], forms[i])
    g.team = g.party[:4]
    g.play()
    _, s = study.settle(g, study.BASE, hero)
    return s, study.depart(s) if s.finished == "cleared" else None


def transfer(game, crew, hero, seed, panel, route, policy, extra):
    if route and route.ready:
        return test.resolve(
            game, crew, hero, seed, panel, route, policy, powers=more.Powers if extra else None
        )
    f, slots = portal.frame(None, game)
    return Counter(safe=f.safe, dead=f.dead, slots=slots)


def row(crew, forms, hero, seed, mode, panel, cost, extra, full, quick=False, strict=False):
    game, route = path(crew, forms, hero, seed, mode, panel, cost, extra)
    outcomes = {}
    log = {}
    identical = False
    for method in TRAITS if full else test.PLANS:
        if not full and not strict and method != "shared":
            if "first" in outcomes and identical:
                outcomes[method] = outcomes["first"]
                continue
            if "both" in outcomes and not outcomes["both"][FIELDS.index("decisions")]:
                outcomes[method] = outcomes["both"]
                continue
        report = transfer(game, crew, hero, seed, panel, route, method, extra)
        if method == "first":
            identical = not report["attempt"] and not report["approach"]

        if report.get("probe"):
            log[method] = report["probe"]
        outcomes[method] = [report[k] for k in FIELDS]
        if quick and method == "first" and not report["pressure"]:
            # Even the earliest trigger never presents a visible decision.
            # With identical triage, all later policies follow the same path.
            require(full and not (report["approach"] or report["attempt"]), "unseen change")
            return dict.fromkeys(TRAITS, outcomes[method]), {}
    if not full:
        # These all agree up to the first one-down decision. Track the
        # alternative's next cycle with actual turns, not a lookup table.
        for k in set(test.PLANS) - {"first", "last", "stay", "public", "nearby", "save", "shared", "protect"}:
            comparable = lambda x: {
                name: v for name, v in log.get(x, {}).items() if name not in ("events", "go")
            }
            require(comparable(k) == comparable("both"), "different prefixes")
        log = {
            k: v for k, v in log.items() if k in ("both", "standard", "public", "save", "nearby", "protect")
        }
    else:
        log = {}
    return outcomes, log


def archive():
    # A new rule at the station has no effect on parties who never
    # reached it. Preserve their complete denominator and prior outcomes.
    folder = ROOT / "docs/work-notes/secure-20261219"
    index = json.loads((folder / "audit.json").read_bytes())["files"]
    file = folder / "seats.csv.gz"
    require(
        sha(file.read_bytes()) == next(h for name, n, h in index if name == file.name), "changed approach"
    )
    data = {}
    with gzip.open(file, "rt", encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            key = ((r["identity"], r["role"], r["variant"]), r["mode"], int(r["batch"]))
            values = bytes.fromhex(r["data"])
            require(key not in data and len(values) == 286 * len(prior_day.FIELDS), "invalid prior")
            data[key] = values
    return data


def previous(data, key, mode, seed):
    if data is None:
        return None
    b, j = divmod(seed, 10000)
    width = len(prior_day.FIELDS)
    values = data[key, mode, b][j * width : (j + 1) * width]
    if values[prior_day.FIELDS.index("dispatch")]:
        return None
    r = dict(zip(prior_day.FIELDS, values, strict=True))
    require(not r["joined"] and not r["held"], "nonparticipant")
    record = bytes([r["safe"], r["dead"], 0, r["slots"]] + [0] * (len(FIELDS) - 4))
    return (record * len(TRAITS)).hex()


def one(case, jobs, options, panels, cost, dataset, data=None):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    cache = {}
    rec = []
    full = dataset in ("check", "whole")
    for key, hands in jobs:
        h = crew[hero] = rng.hand(hands, hero)
        name = key[0]
        extra = name in more.PACKAGES
        forms[hero] = more.prepared(name, h) if extra else choose(name, h)
        mark = base.hand_group(h, cost, forms[hero]), extra
        if mark not in cache or dataset != "whole":
            batch = []
            for mode, panel in sorted(panels.items()):
                try:
                    saved = previous(data, key, mode, seed)
                    if saved is not None:
                        batch.append(saved)
                        continue
                    outcome, log = row(
                        tuple(crew),
                        forms,
                        hero,
                        seed,
                        mode,
                        panel,
                        cost,
                        extra,
                        full,
                        dataset == "whole",
                        seed % 10000 in (0, 113, 219),
                    )
                    if full:
                        batch.append(bytes(x for m in TRAITS for x in outcome[m]).hex())
                    else:
                        batch.append([name, mode, outcome, log])
                except Exception as exc:
                    raise ValueError((seed, key, mode, seats, trio)) from exc
            cache[mark] = batch
        rec.extend(cache[mark])
    return [seed, len(jobs) if dataset == "check" else len(cache), rec]


def load(folders, health, dataset):
    cards = base.trials.load(folders, base.trials.SIGNATURE)
    options = base.trials.teams.choices(cards)
    costs = base.profile.catalogue(health, cards)
    panels, _ = base.trials.day.fields()
    jobs = (
        base.pick(cards, "whole")
        if dataset in ("check", "whole")
        else [(k, v) for k, v in base.pick(cards, "compare") if k[0] in study.CANDIDATES]
    )
    require(len(jobs) == (548 if dataset in ("check", "whole") else 15), "missing case")
    return jobs, options, panels, costs


def work(args):
    dataset = args[0]
    *folders, health, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    inputs = load(folders, health, dataset)
    data = archive() if dataset == "whole" else None
    rows = []
    for c in cases(dataset)[i::n]:
        row = one(c, *inputs, dataset, data)
        rows.append(row)
        if dataset == "whole":
            temp = out / f"{c[0]}.pending"
            temp.write_text(json.dumps(row, separators=(",", ":")))
            temp.rename(temp.with_suffix(".done"))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_trials", sys.argv[1:-1], int(sys.argv[-1]))
